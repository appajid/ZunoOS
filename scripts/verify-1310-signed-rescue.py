"""Verify the returned offline signature and provision only a disposable QEMU disk."""
import argparse
import json
import os
from pathlib import Path
import runpy
import secrets
import subprocess
import tempfile
import time
from types import SimpleNamespace
from test_graphics import png_from_ppm

scripts = Path(__file__).resolve().parent
h = runpy.run_path(str(scripts/'prepare-1310-admission-rescue.py'))
signed = runpy.run_path(str(scripts/'run-rc2-signed.py'))
digest = h['digest']
request_sha = '374f739adabbd34d09358dea1b4c3985d24d19d1e44eb018aca96c16fffd2508'


def boot_desktop(arch, image, scratch, out, label, unlock, keys):
    log = out/f'{label}-boot.log'
    with tempfile.TemporaryDirectory(prefix='zr-') as short:
        sock = Path(short)/'q'
        for endpoint in ('in','out'):
            os.mkfifo(str(sock)+'.'+endpoint,0o600)
        devices = ['-device','virtio-gpu-pci,xres=1024,yres=768','-device','qemu-xhci',
                   '-device','usb-kbd','-device','usb-tablet','-chardev',f'pipe,id=control,path={sock}','-mon','chardev=control,mode=control']
        if arch == 'arm64':
            dtb = scratch/f'{label}.dtb'
            runpy.run_path(str(scripts/'prepare-arm64-uefi-rtc-dtb.py'))['prepare_dtb'](dtb)
            devices.extend(['-dtb',str(dtb)])
        boot = h['guest_api']['Guest'](arch,image,log,scratch,devices,image_format='qcow2',arm_device_tree=arch=='arm64')
        try:
            boot.wait('ZUNO_M9 GRUB_SELECT slot=A')
            boot.wait('ZUNO_M9 HEALTHY slot=A version=1.3.10',keys[unlock])
            trace = log.read_bytes()
            h['require'](boot.unlock_count==1 and b'debug-shell.service' not in trace,'Unexpected unlock or debug shell')
            if b'GREETER_FRAME' not in trace:
                boot.wait('GREETER_FRAME')
            qmp=runpy.run_path(str(scripts/'run-c3-desktop-r2.py'))['StdioQMP']
            with open(str(sock)+'.in','r+b',buffering=0) as writer, open(str(sock)+'.out','r+b',buffering=0) as reader:
                q=qmp(SimpleNamespace(stdin=writer,stdout=reader))
                time.sleep(1)
                for char in keys['login']:
                    q.key(char)
                q.key('ret')
                boot.wait('LOGIN_ACTIVE',timeout=55)
                boot.wait('ZUNO_M110 UNLOCKED',timeout=45)
                time.sleep(1.5)
                screen = scratch/f'{label}.ppm'
                q.execute('screendump',{'filename':str(screen)})
                png_from_ppm(screen,out/f'{label}-desktop.png')
        finally:
            boot.close()
            signed['credentials_absent'](log,keys)
    return dict(slot='A',version='1.3.10',unlock=unlock,graphical_login=True,
                serial_sha256=digest(log),screen_sha256=digest(out/f'{label}-desktop.png'))


def verify(arch, attempt):
    os.umask(0o077)
    evidence=h['evidence']
    kit=evidence/'Offline-Signing'
    h['require'](digest(kit/'signing-request.json')==request_sha,'Signing request changed')
    request=json.loads((kit/'signing-request.json').read_bytes())
    root, expected, receipt=h['authenticate'](arch)
    pre=evidence/arch/('run-2' if arch=='amd64' else 'run-1')
    proof=json.loads((pre/'verification.json').read_bytes())
    pin=kit/f'{arch}-rescue-template-pin.txt'
    h['require'](digest(pin)==request['inputs'][pin.name] and pin.read_bytes()==(pre/'rescue-template-pin.txt').read_bytes()
                 and pin.read_text()==f"ZUNO_RESCUE_PIN_V1\n{arch} {proof['rescue_template_sha256']}\n"
                 and proof['root_sha256']==expected,'Candidate pin mismatch')
    public=h['public']/'rescue'
    subprocess.run([h['ssl'],'verify','-crl_check','-CAfile',public/'ca.pem','-CRLfile',public/'crl.pem',public/'leaf.pem'],check=True)
    base=Path(proof['overlay'])
    h['require'](digest(base)==proof['overlay_sha256'],'Staged rescue changed')
    cms=evidence/'public-signatures'/f'{arch}-rescue.cms'
    if not cms.is_file():
        raise FileNotFoundError(f'Waiting for offline signature {cms}')
    if cms.stat().st_size>32768:
        raise ValueError('Unexpected CMS size')
    signature=cms.read_bytes()
    with tempfile.TemporaryDirectory(prefix=f'{arch}-provision-',dir=h['bulk']) as temp:
        scratch=Path(temp)
        cms_copy=scratch/'rescue.cms'
        cms_copy.write_bytes(signature)
        decoded=subprocess.check_output([h['ssl'],'cms','-verify','-binary','-inform','DER','-in',cms_copy,
            '-content',pin,'-CAfile',public/'ca.pem','-nointern','-certfile',public/'leaf.pem','-purpose','any'])
        h['require'](decoded==pin.read_bytes(),'Signed message mismatch')
        out=evidence/arch/f'signed-rescue-{attempt}'
        out.mkdir()
        disk=h['bulk']/f'{arch}-signed-rescue-{attempt}.qcow2'
        if disk.exists():
            raise FileExistsError(disk)
        subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',base,disk],check=True)
        transport=scratch/'public.raw'
        transport.write_bytes(signature+b'\x00'*(-len(signature)%512))
        # Boot only the new writable overlay. Attaching two clones with the
        # same filesystem UUID can make initramfs choose the wrong rescue root.
        g=h['guest_api']['Guest'](arch,disk,out/'seal.log',scratch,
             ['-drive',f'file={transport},format=raw,if=virtio,readonly=on'],
             image_format='qcow2',prioritize_os_disk=True)
        try:
            g.wait('ZUNO_RESCUE# ')
            g.send("stty -echo; echo SEAL_''READY")
            g.wait('SEAL_READY')
            g.send('test "$(findmnt -rn -o SOURCE /)" = /dev/vda3 && '
                   'test "$(blkid -s LABEL -o value /dev/vda3)" = C2ROOT && '
                   'test "$(blockdev --getro /dev/vda)" = 0 && test "$(blockdev --getro /dev/vdb)" = 1 && '
                   'blockdev --setrw /dev/vda3 && mount -o remount,rw / && p=/etc/zunoos/install-source.pin && '
                   f'test "$(cat "$p")" = "{arch} {proof["rescue_template_sha256"]}" && test ! -e "$p.cms" && '
                   f'head -c {len(signature)} /dev/vdb >"$p.cms" && chmod 644 "$p.cms" && '
                   f'echo "{digest(cms_copy)}  $p.cms" | sha256sum -c && sync && mount -o remount,ro / && echo PIN_SEALED_OK')
            g.wait('PIN_SEALED_OK',timeout=60)
            g.shutdown('poweroff -f')
        finally:
            g.close()
        workspace=scratch/'work.qcow2'
        signed['overlay'](signed['BUILD']/arch/'signed-rescue-work.img',workspace)
        (scratch/'rescue-template-pin.txt').symlink_to(pin)
        (scratch/'managed-alpha.squashfs').symlink_to(root)
        keys={name:secrets.token_hex(16) for name in ['disk','recovery','login']}
        log=out/'provision.log'
        size=(signed['BASES']/arch/'fresh-installed.img').stat().st_size
        devices=['-drive',f'file={workspace},format=qcow2,if=virtio,discard=unmap']
        for label in ['fresh','restored']:
            image=scratch/f'{label}.qcow2'
            subprocess.run(['qemu-img','create','-q','-f','qcow2',image,str(size)],check=True)
            devices.extend(['-drive',f'file={image},format=qcow2,if=virtio,detect-zeroes=unmap,discard=unmap'])
        g=h['guest_api']['Guest'](arch,disk,log,scratch,devices,readonly=True,image_format='qcow2',prioritize_os_disk=True)
        try:
            g.wait('ZUNO_RESCUE# ')
            g.send("stty -echo; echo PROVISION_''READY")
            g.wait('PROVISION_READY')
            h['guest_api']['check_policies'](g,h['public'].parent,('rescue','bootstrap'))
            h['guest_api']['provision_from_signed_rescue'](g,arch,scratch,keys,expected_version='1.3.10')
            script=(scripts/'recover-1310-fresh-install.sh').read_text()
            g.send("cat > /run/recovery-check.sh <<'ZUNO_END'\n"+script+"ZUNO_END")
            g.send('sh /run/recovery-check.sh; echo ZUNO_RECOVERY_EXIT=$?')
            trace=g.wait('ZUNO_RECOVERY_EXIT=',timeout=2400)
            h['require'](g.wait('\n').strip()==b'0' and b'ZUNO_RESTORED_EXPORT_VERIFIED' in trace,'Recovery failed')
            g.shutdown('sync; umount /work && poweroff -f')
        finally:
            g.close()
            signed['credentials_absent'](log,keys)
        boots={label:boot_desktop(arch,scratch/f'{label}.qcow2',scratch,out,label,role,keys)
               for label,role in [('fresh','disk'),('restored','recovery')]}
        (out/'verified.json').write_text(json.dumps(dict(version='1.3.10',architecture=arch,root_sha256=expected,
            template_sha256=proof['rescue_template_sha256'],rescue_cms_sha256=digest(cms_copy),
            overlay_sha256=digest(disk),serial_sha256=digest(log),encrypted_new_image=True,
            verified_slots=['A','B'],boots=boots,restored_header=True,non_header_bytes_preserved=True,physical_test=False),indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('architecture',choices=('amd64','arm64'))
    parser.add_argument('attempt',type=int)
    args=parser.parse_args()
    verify(args.architecture,args.attempt)
