"""Boot a newly built rescue without writable drives. No signing keys or install target."""
from core06_r4 import *
job,b=r4_job('make',arch)
img=Path(b['file'])
need(img==scratch/job.name/'rescue-awaiting-signature.img' and stable(img)==b['stamp'],'read-only image')
need(sha(job/'assembly.log')==b['assembly'] and sha(job/'rescue-template-pin.txt')==b['pin'],'assembly identity')
pin=f"{arch} {b['template']}\n"
need((job/'rescue-template-pin.txt').read_text()=='ZUNO_RESCUE_PIN_V1\n'+pin,'pin bytes')
spec=refs[arch]['rescue']
prior=handoff
old=prior/'Offline-Signing'/(arch+'-rescue-template-pin.txt')
cms=prior/'public-signatures'/(arch+'-rescue.cms')
need(sha(cms)==b['old_cms']==spec['cms_sha256'] and sha(old)==b['previous_pin']==spec['signed_pin_sha256'],'R3 signature identity')
leaf=trust/'rescue/leaf.pem'
need(digest(subprocess.check_output([openssl,'x509','-in',leaf,'-outform','DER']))==spec['rescue_leaf_der_sha256'],'signer')
certs=['-no-CAstore','-no-CApath','-CAfile',trust/'rescue/ca.pem']
subprocess.run([openssl,'verify','-crl_check','-x509_strict',*certs,'-CRLfile',trust/'rescue/crl.pem',leaf],check=True)
def verify_old(document):
    return subprocess.run([openssl,'cms','-verify','-binary','-inform','DER','-in',cms,'-content',document,
                           '-nointern','-certfile',leaf,*certs,'-purpose','any'],capture_output=True)
yes=verify_old(old)
no=verify_old(job/'rescue-template-pin.txt')
need(yes.returncode==0 and yes.stdout==old.read_bytes() and no.returncode!=0 and
     b'content verify error' in no.stderr,'host positive/negative CMS pair')
write(out/'control.log',(yes.stderr+no.stderr).decode(errors='replace'))
support=runpy.run_path(str(scripts/'storage-profile-rescue.py'))
log=out/'boot.log'
with tempfile.TemporaryDirectory(dir=scratch) as temp:
    g=support['Guest'](arch,img,log,Path(temp),[],readonly=True,prioritize_os_disk=True)
    try:
        support['prompt'](g)
        def check(cmd):support['check'](g,cmd,1100)
        check('test "$(findmnt -rn -o SOURCE /)" = /dev/vda3; test "$(findmnt -rn -o SOURCE /payload)" = /dev/vda4; '
              'for d in /dev/vda /dev/vda3 /dev/vda4; do test "$(blockdev --getro "$d")" = 1; done; '
              'for d in / /payload; do findmnt -rn -o OPTIONS "$d" | grep -Eq "(^|,)ro(,|$)"; done; '
              f'echo "{spec["binding_tool_sha256"]}  /usr/bin/zuno-rescue" | sha256sum -c; '
              f'echo "{spec["initrd_sha256"]}  /boot/initrd.img" | sha256sum -c; '
              f'echo "{digest(pin.encode())}  /etc/zunoos/install-source.pin" | sha256sum -c; '
              f'echo "{b["old_cms"]}  /etc/zunoos/install-source.pin.cms" | sha256sum -c; '
              'rc=0; zuno-rescue-verify verify-rescue-pin || rc=$?; test "$rc" = 2; echo R4_PRIOR_CMS_REFUSED')
        print(arch,'read-only rescue booted, prior CMS refused',flush=True)
        check(f'echo "{b["template"]}  /payload/install-template.img" | sha256sum -c; '
              'L=$(losetup --read-only --find --show --partscan /payload/install-template.img); udevadm settle; '
              'd="${L}p4"; test "$(blkid -s PARTLABEL -o value "$d")" = ZUNO_ROOT_A; '
              'test "$(blockdev --getro "$d")" = 1; test "$(blockdev --getsize64 "$d")" = 1073741824; '
              f'echo "{b["partition"]}  $d" | sha256sum -c; '
              'mkdir /run/inspect; mount -t squashfs -o ro "$d" /run/inspect; '
              'test "$(cat /run/inspect/usr/lib/zunoos/system-version)" = 1.3.10; '
              'test -s /run/inspect/etc/systemd/system/zuno-desktop-update@.service; '
              'test -s /run/inspect/etc/systemd/system/state-inbox.mount; '
              f'echo "{b["worker"]}  /run/inspect/usr/lib/zunoos/zuno-update" | sha256sum -c; '
              'umount /run/inspect; mount -t ext2 -o ro "${L}p3" /run/inspect; '
              f'echo "{b["kernel"]}  /run/inspect/zuno-guard-kernel" | sha256sum -c; '
              f'echo "{b["initrd"]}  /run/inspect/zuno-guard-initrd" | sha256sum -c; '
              f'echo "{b["cfg"]}  /run/inspect/grub/grub.cfg" | sha256sum -c; '
              'umount /run/inspect; losetup -d "$L"; echo R4_ROOT_INSPECTED')
        g.shutdown('poweroff -f')
    finally:g.close()
t=trace(log,['ZUNO_RESCUE_FS VERIFIED device=/dev/vda3 passes=5','ZUNO_RESCUE_READY arch='+arch,
             '/usr/bin/zuno-rescue: OK','/boot/initrd.img: OK','/etc/zunoos/install-source.pin: OK',
             '/etc/zunoos/install-source.pin.cms: OK','ZUNO_TRUST REFUSED cms-chain-signature-time-crl',
             'R4_PRIOR_CMS_REFUSED','STEP_RC=0','/payload/install-template.img: OK',
             '/run/inspect/usr/lib/zunoos/zuno-update: OK','/run/inspect/zuno-guard-kernel: OK','/run/inspect/zuno-guard-initrd: OK','/run/inspect/grub/grub.cfg: OK','R4_ROOT_INSPECTED','STEP_RC=0','reboot: Power down'])
strict_fsck(t,'C2ROOT')
need('RESCUE_PIN_VERIFIED' not in t and 'SQUASHFS error' not in t and t.count('ZUNO_TRUST REFUSED')==1,'refusal scope')
need(stable(img)==b['stamp'] and measure(img)==b['media'],'readback')
finish(build=job.name,installer=b['media']['sha256'],template=b['template'],
       worker=b['worker'],pin=b['pin'],old_refused=True,original_control=True,boot=sha(log),control=sha(out/'control.log'))
print('PASS',arch,'read-only template, worker, previous CMS refusal and image readback')
