"""Exercise retained desktop app data across a signed update and operator rollback."""
import argparse
import configparser
import io
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import time
from PIL import Image

scripts = Path(__file__).resolve().parent
qa = runpy.run_path(str(scripts/'test-fresh-uninstall.py'))
support = qa['lab']['support']
read_only_audit = runpy.run_path(str(scripts/'audit-fresh-uninstall.py'))['audit']
visible = runpy.run_path(str(scripts/'verify-fresh-app-reboots.py'))['visible']
reports = (scripts.parent/'build/fresh-retention-ab-r1').resolve()
disks = (reports/'artifacts').resolve()
read = lambda path: json.loads(path.read_bytes())


def prepare_serial_fixture(arch, disk, out, rescue, inspector_arch, inspector_format, tmp):
    tty = 'ttyS0' if arch=='amd64' else 'ttyAMA0'
    check = support['check']
    dev = support['disk_args'](disk,'qcow2','test-child')
    g = support['Guest'](inspector_arch,rescue,out/'instrument.log',tmp,dev,readonly=True,
                         image_format=inspector_format,prioritize_os_disk=True)
    try:
        support['prompt'](g)
        check(g,'test "$(cat /sys/block/vdb/serial)" = test-child; '
              'part=$(blkid -t LABEL=ZUNOBOOT -o device /dev/vdb*); test -b "$part"; '
              'mkdir /run/grubtest; mount "$part" /run/grubtest; cd /run/grubtest/grub; '
              'test ! -e original-retention.cfg; test "$(grep -c "^linux " grub.cfg)" = 1; '
              '! grep -q debug_shell grub.cfg || exit 1; cp grub.cfg original-retention.cfg; '
              'sha256sum original-retention.cfg >retention-checksum; '
              f"sed '/^linux /s/$/ systemd.debug_shell={tty} systemd.mask=serial-getty@{tty}.service/' original-retention.cfg >grub.cfg; "
              'grep -q debug_shell grub.cfg; sync; cd /; umount /run/grubtest')
        g.shutdown('poweroff -f')
    finally:
        g.close()


def control(arch, source, disk, out, slot, expected, keys, *, interrupt=None, before_retry=None, after_stage=None, package_media=None, running_version=None, manifest_path=None, stage_timeout=120, rollback_to=None, audit_only=None):
    """Temporary serial control on a QA child. Restore GRUB before the ordinary boot."""
    if rollback_to is not None and (slot, rollback_to) not in (('A','B'),('B','A')):
        raise ValueError('Rollback requires opposite slots')
    installing = slot=='A' and rollback_to is None
    if source.stat().st_mode & 0o222 or disk.exists():
        raise ValueError('Expected frozen parent and fresh overlay')
    out.mkdir()
    subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',source,disk],check=True)
    if package_media:
        rescue = package_media/'managed-alpha-rescue.img'
        inspector_arch, inspector_format = arch, 'raw'
    else:
        receipt = read(support['reports']/'arm64-stage-r2/receipt.json')
        rescue = Path(receipt['media'])
        if support['sha'](rescue) != receipt['media_sha256']:
            raise ValueError('Inspector identity')
        inspector_arch, inspector_format = 'arm64', 'qcow2'
    check = support['check']
    with tempfile.TemporaryDirectory(dir=disk.parent) as folder:
        tmp = Path(folder)
        prepare_serial_fixture(arch, disk, out, rescue, inspector_arch, inspector_format, tmp)
        dev = ['-device','virtio-gpu-pci,xres=1024,yres=768','-device','qemu-xhci',
               '-device','usb-kbd','-device','usb-tablet']
        if arch=='arm64':
            dtb = tmp/'qemu.dtb'
            runpy.run_path(str(scripts/'prepare-arm64-uefi-rtc-dtb.py'))['prepare_dtb'](dtb)
            dev.extend(['-dtb',str(dtb)])
        if installing:
            bundle = (package_media/'managed-alpha-update.raucb' if package_media else reports/arch/'media/managed-alpha.raucb')
            dev += ['-virtfs',f'local,path={bundle.parent.resolve()},mount_tag=retention,security_model=none,readonly=on']
        log = out/'control.log'
        g = support['Guest'](arch,disk,log,tmp,dev,image_format='qcow2',prioritize_os_disk=True,
                             arm_device_tree=arch=='arm64',memory_mib=3072)
        try:
            version = running_version or ('1.3.10' if slot=='A' else '1.3.11')
            g.wait('ZUNO_M9 GRUB_SELECT slot='+slot,keys['disk'])
            g.wait(f'ZUNO_M9 HEALTHY slot={slot} version={version}',keys['disk'])
            g.send("stty -echo; echo QA_CONTROL_''ACTIVE")
            g.wait('QA_CONTROL_ACTIVE',timeout=40)
            check(g,'cd /boot-state/grub; sha256sum -c retention-checksum; '
                  'mv original-retention.cfg grub.cfg; test "$(sha256sum grub.cfg | cut -c1-64)" = "$(cut -c1-64 retention-checksum)"; '
                  'rm retention-checksum; sync; echo GRUB_ORIGINAL_RESTORED')
            if installing:
                check(g,'mount -t 9p -o ro,trans=virtio,version=9p2000.L retention /state/inbox; '
                      'findmnt -T /state/rauc; df -k /state/rauc; cd /state/inbox; '
                      f'echo "{expected["bundle_sha256"]}  {bundle.name}" | sha256sum -c',600)
                if audit_only is not None:
                    audit_only(g)
                    g.shutdown('sync; systemctl poweroff')
                    disk.chmod(0o400)
                    return
                if interrupt:
                    interrupt(g)
                    if g.process.poll() is None:
                        raise RuntimeError('Expected the interrupted guest to be stopped')
                    disk.chmod(0o400)
                    return
                if before_retry:
                    before_retry(g)
                g.send(f'/usr/lib/zunoos/zuno-update stage {bundle.name}; echo STAGE_REQUEST_RETURNED')
                g.wait('STAGE_REQUEST_RETURNED',timeout=stage_timeout)
                check(g,'i=0; until /usr/lib/zunoos/zuno-update stage-status >/run/retention-status 2>&1; do '
                      'cat /run/retention-status; grep -Eq "STAGE_PENDING|worker query timed out" /run/retention-status; i=$((i+1)); test "$i" -lt 180; sleep 4; done; '
                      'cat /run/retention-status; grep -F "STAGE_COMPLETE inactive_ready=1 reboot_required=1" /run/retention-status; '
                      f'journalctl -b --no-pager | grep -F "ZUNO_TRUST VERIFIED manifest_sha256={expected["manifest_sha256"]} payload_verity=1"; '
                      'journalctl -b --no-pager | grep -F "INSTALL_WORKER_COMPLETE verified_exit=0"',1500)
                manifest = configparser.ConfigParser()
                manifest.read(manifest_path or reports/arch/'update-manifest.raucm')
                root = manifest['image.rootfs']
                check(g,f'head -c {int(root["size"])} /dev/vda5 | sha256sum | grep -F {root["sha256"]}; '
                      'grub-editenv /boot-state/grub/grubenv list | grep -Fx "ORDER=B A"',600)
                if after_stage:
                    after_stage(g)
            else:
                check(g,'rauc status mark-active other; systemctl stop rauc.service; sync; '
                      f'grub-editenv /boot-state/grub/grubenv list | grep -Fx "ORDER={rollback_to or "A"} {slot}"')
            g.shutdown('systemctl poweroff')
        finally:
            g.close()
            qa['desktop']['host']['previous']['credentials_absent'](log,keys)
    disk.chmod(0o400)


def app_workflow(note):
    observe = qa['observe']
    def workflow(ui):
        ui.event('ZUNO_DESKTOP PAGE id=4',lambda:ui.click(613,719))
        ui.guest.wait('ZUNO_M105 SNAPSHOT valid=1 status_request=1',timeout=65)
        qa['launcher_icon'](ui,bool(note),True,'launcher')
        ui.launch()
        if note:
            observe(ui,'note-list',lambda s:note in s)
            # Focus the Waydroid window, then select the row without leaving the app.
            ui.q.click(400,36)
            clicked = 0
            def reading_pane_ready(_):
                nonlocal clicked
                try:
                    visible(ui.out/'opened.png',note,(345,120,997,235))
                    return True
                except ValueError:
                    clicked += 1
                    if clicked in (4,8,12):
                        ui.q.key('tab' if clicked!=8 else 'down')
                        ui.q.key('ret')
                    else:
                        ui.q.click(130,150)
                    return False
            observe(ui,'opened',reading_pane_ready,timeout=100)
        else:
            observe(ui,'archive-list',lambda s:'extract' in s and 'favorites' in s)
            def top_of(path):
                with Image.open(path) as im:
                    rgb = im.convert('RGB')
                    return next(y for y in range(35,350) if rgb.getpixel((500,y))==(128,128,128))
            top = top_of(ui.out/'archive-list.png')
            ui.click(162,top+148)
            ui.q.key('home')
            ui.q.key('ret')
            time.sleep(2)
            ui.snap('opened')
            with Image.open(ui.out/'opened.png') as image:
                bar=image.crop((161,top+100,342,top+119)).resize((724,76))
                buf=io.BytesIO()
                bar.save(buf,format='PNG')
            addr=subprocess.check_output(['tesseract','stdin','stdout','--psm','6'],input=buf.getvalue(),stderr=subprocess.DEVNULL).decode().lower()
            if 'maplezip' not in ''.join(c for c in addr if c.isalnum()):
                raise ValueError('Unexpected archive address '+addr)
    return workflow


def run(arch, app, attempt, staged_attempt=None):
    os.umask(0o077)
    parent = app+('-keep-2' if app=='7zip' else '-keep-1')
    fixtures = read(reports/'starting-disks.json')
    case = fixtures['cases'][arch+'/'+parent]
    source = Path(case['source_chain'][0])
    if any(Path(p).stat().st_mode & 0o222 for p in case['source_chain']):
        raise ValueError('Source chain must be immutable')
    keys = read(scripts.parent/'config/c2-credentials.local.json')[arch]
    proof = read(reports/'signed-bundle-verification.json')['architectures'][arch]
    note = case['saved_item'].get('note')
    workflow = app_workflow(note)
    for previous,slot,version in [('A','B','1.3.11'),('B','A','1.3.10')]:
        ctl = f'{app}-{attempt}-control-{previous}'
        label = f'{app}-{attempt}-desktop-{slot}'
        qa_disk = disks/arch/(ctl+'.qcow2')
        if staged_attempt and previous=='A':
            old = f'{app}-{staged_attempt}-control-A'
            frozen = disks/arch/(old+'.qcow2')
            if frozen.stat().st_mode & 0o222:
                raise ValueError('Staging checkpoint was not finalized')
            chain = json.loads(subprocess.check_output(['qemu-img','info','--backing-chain','--output=json',frozen]))
            if Path(chain[1]['filename']).resolve() != source.resolve():
                raise ValueError('Unexpected staging parent')
            log = (reports/arch/old/'control.log').read_bytes()
            for marker in [proof['manifest_sha256'],'INSTALL_WORKER_COMPLETE verified_exit=0','ORDER=B A','reboot: Power down']:
                if marker.encode() not in log:
                    raise ValueError('Incomplete staging checkpoint')
            qa_disk.symlink_to(frozen.name)
            (reports/arch/ctl).symlink_to(old)
        else:
            control(arch,source,qa_disk,reports/arch/ctl,previous,proof,keys)
        qa['desktop']['exercise'](arch,app,label,ctl,'reboot',location=(disks,reports),workflow=workflow,
                                  expected_slot=slot,expected_version=version)
        source = disks/arch/(label+'.qcow2')
        out = reports/arch/label
        rec = dict(arch=arch,app=app,phase='keep',slot=slot,version=version,note=note,disk=str(source))
        (out/'verified.json').write_text(json.dumps(rec,indent=2)+'\n')
        read_only_audit(arch,label,location=(disks,reports))
        audit=read(out/'data-audit.json')
        for k,v in case['saved_item'].items():
            if k not in ('log_file','log_sha256','observer') and audit[k]!=v:
                raise ValueError('Retained item changed: '+k)
        print(arch,app,slot,version,'verified',flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('arch',choices=['amd64','arm64'])
    p.add_argument('app',choices=['7zip','notepad'])
    p.add_argument('attempt')
    p.add_argument('--staged-attempt')
    run(**vars(p.parse_args()))
