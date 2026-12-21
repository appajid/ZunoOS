"""Boot a signed trial, withhold its desktop frame, and verify both original documents."""
import argparse
import base64
import hashlib
import json
import re
import runpy
import shlex
import subprocess
import tempfile
import time
from pathlib import Path

import apk_note_lifecycle
from test_desktop import chord

scripts = Path(__file__).resolve().parent
W = runpy.run_path(str(scripts/'test-notepadpp-signed-ab.py'))
QA = W['QA']
signed = W['signed']
folder = W['original'].with_name('dual-note-auto-rollback-r1')
sha = W['sha']


def run(arch, phase, attempt):
    work = folder/arch
    work.mkdir(parents=True, exist_ok=True)
    android_source = W['original']/arch
    win_source = W['destination']/arch
    android = json.loads((android_source/'seed-receipt.json').read_bytes())
    windows = json.loads((win_source/'save-receipt.json').read_bytes())
    prior_bytes = ((win_source/'save-receipt.json').resolve().parent/'document-readback.txt').read_bytes()
    assert hashlib.sha256(prior_bytes).hexdigest() == windows['file_sha256']
    out = work/f'{phase}-{attempt}'
    overlay = out.with_suffix('.qcow2')
    accepted = work/(phase+'.qcow2')
    if out.exists() or overlay.exists() or accepted.exists():
        raise FileExistsError(out)
    prior = dict(before=None, install='before', failure='install', after='failure')[phase]
    parent = ((work/(prior+'.qcow2')) if prior else android_source/'seed-accepted.qcow2').resolve(strict=True)
    media = signed/arch/'media'
    proof = json.loads((signed/'signed-bundle-verification.json').read_bytes())['architectures'][arch]
    images = W['images']/arch
    disks = [(images/'windows.squashfs','zuno-winprofile',True),(images/'android.squashfs','zuno-droidprofile',True)]
    receipt = dict(arch=arch,phase=phase,parent=str(parent),physical_arm64='pending')
    root_a = images/'root.squashfs'
    root_b = signed/arch/'root.squashfs'

    def checks(when,q,log,action,wait,login,capture,send,type_text):
        cmd = QA['serial_command'](log,send)
        if when=='greeter':
            wait('root@zunoos:/#')
            action('DUAL_SERIAL_READY',lambda:send("stty -echo; printf '\\nDUAL_SERIAL_''READY\\n'"))
            cmd('grep -qw rauc.slot=A /proc/cmdline && test "$(cat /usr/lib/zunoos/system-version)" = 1.3.1')
            assert cmd(f'head -c {root_a.stat().st_size} /dev/vda4 | sha256sum').split()[0]==sha(root_a)==android['root_sha256']
            assert cmd('findmnt -nro SOURCE -T /state')=='/dev/mapper/zuno-state'
            receipt['state_uuid']=cmd('blkid -s UUID -o value /dev/mapper/zuno-state')
            assert receipt['state_uuid']==android['state_uuid']==windows['state_uuid']
            assert cmd('cat /state/installation-complete')==android['installation']==windows['installation']
            receipt['grubenv']=cmd('grub-editenv /boot-state/grub/grubenv list')
            if phase=='after':
                flags=receipt['grubenv'].splitlines()
                assert 'B_TRY=1' in flags and 'A_OK=1' in flags and 'A_TRY=0' in flags
                assert 'systemd.mask=zuno-session.service' not in cmd('cat /proc/cmdline')
                receipt['original_a_sha256']=sha(root_a)
                receipt['retained_b_sha256']=cmd(f'head -c {root_b.stat().st_size} /dev/vda5 | sha256sum',timeout=420).split()[0]
                assert receipt['retained_b_sha256']==sha(root_b)
            return
        if phase=='install':
            assert sha(media/'managed-alpha.raucb')==proof['bundle_sha256']
            cmd('mount -t 9p -o ro,trans=virtio,version=9p2000.L rc2-qa /state/inbox')
            status=cmd('/usr/lib/zunoos/zuno-update stage managed-alpha.raucb; rc=$?; while [ "$rc" = 75 ]; do sleep 2; /usr/lib/zunoos/zuno-update stage-status; rc=$?; done; exit "$rc"',timeout=1500)
            journal=cmd('journalctl -b --no-pager | grep -E "ZUNO_TRUST VERIFIED|INSTALL_WORKER_COMPLETE" | tail -6')
            assert 'ZUNO_TRUST VERIFIED manifest_sha256='+proof['manifest_sha256']+' payload_verity=1' in journal
            assert 'INSTALL_WORKER_COMPLETE verified_exit=0' in journal
            (out/'update.log').write_text(status+'\n'+journal+'\n')
            assert cmd(f'head -c {root_b.stat().st_size} /dev/vda5 | sha256sum',timeout=420).split()[0]==sha(root_b)
            env=cmd('grub-editenv /boot-state/grub/grubenv list')
            assert 'ORDER=B A' in env.splitlines()
            cfg='/boot-state/grub/grub.cfg'
            data=cmd('cat '+cfg)
            (out/'boot-original.cfg').write_text(data+'\n')
            assert data.count('set rootpart=5')==data.count(' ro rootfstype=')==1
            changed=data.replace('set rootpart=5','set rootpart=5\n  set zuno_test_fault=systemd.mask=zuno-session.service').replace(' ro rootfstype=',' $zuno_test_fault ro rootfstype=')
            # Small targeted substitutions avoid transporting a full GRUB script over UART.
            cmd("sed -i 's/set rootpart=5/set rootpart=5\\n  set zuno_test_fault=systemd.mask=zuno-session.service/;s/ ro rootfstype=/ $zuno_test_fault ro rootfstype=/' "+cfg)
            assert cmd('cat '+cfg)==changed
            (out/'boot-fault.cfg').write_text(changed+'\n')
            assert cmd('grub-editenv /boot-state/grub/grubenv list')==env
            receipt.update(staged_env=env,root_b_sha256=sha(root_b),**proof)
        else:
            doc=W['document']
            if phase=='before':
                cmd('systemctl start zuno-notepad@prepare.service')
                wait('M11_PREPARED',timeout=420)
                cmd(f'test ! -e {doc} && printf %s '+base64.b64encode(prior_bytes).decode()+f' | base64 -d > {doc} && chown zuno-notepad:zuno-notepad {doc} && chmod 600 {doc} && sync')
            assert cmd(f'sha256sum {doc}').split()[0]==windows['file_sha256']
            assert cmd('sha256sum '+W['exe']).split()[0]==windows['editor_sha256']
            cmd('systemctl start zuno-notepad@reopen.service')
            wait('M11_GUI_LAUNCH action=reopen',timeout=150)
            W['ocr'](q,out,'windows-open',' '.join(windows['marker'].split()[1:]),120)
            chord(q,'ctrl','end')
            W['ocr'](q,out,'notepadpp-file',windows['marker'],120)
            chord(q,'alt','f4')
            wait('M11_GUI_EXIT action=reopen',timeout=120)
            assert cmd(f'sha256sum {doc}').split()[0]==windows['file_sha256']
            receipt.update(windows_file_sha256=windows['file_sha256'],windows_text=windows['marker'])
            def choose(index):
                q.key('home')
                for _ in range(index): q.key('right')
                q.key('ret')
            action('ZUNO_DESKTOP PAGE id=4',lambda:choose(4))
            choose(9 if arch=='amd64' else 5)
            wait(': ZUNO_ANDROID_SETTINGS_REQUESTED\r',timeout=950)
            send('p=$(systemctl show -p MainPID --value zuno-android-settings.service)')
            send('a() { nsenter -t "$p" -m -n -- lxc-attach -P /var/lib/waydroid/lxc -n waydroid -- /system/bin/env PATH=/system/bin:/system/xbin "$@"; }')
            if arch=='amd64':
                # The translated guest can report Settings before its first-boot broadcasts settle.
                ready=cmd('a timeout 120 cmd activity wait-for-broadcast-idle',timeout=140,check=False)
                (out/'android-broadcasts.txt').write_text(ready+'\n')
            try:
                receipt['android']=apk_note_lifecycle.run(arch,out,cmd,capture,phase='read',expected_note=android['note'])
            except Exception:
                diagnostic=cmd('grep -E "MemAvailable|SwapFree" /proc/meminfo; systemctl show -p ActiveState zuno-android-settings.service; a getprop sys.boot_completed; a logcat -d -b crash -t 45 | tail -45',timeout=45,check=False)
                (out/'android-diagnostic.txt').write_text(diagnostic+'\n')
                raise
        cmd('sync')

    if phase=='failure':
        out.mkdir()
        subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',parent,overlay],check=True)
        overlay.chmod(0o600)
        keys=json.loads((scripts.parent/'config/c2-credentials.local.json').read_bytes())[arch]
        Guest=runpy.run_path(str(scripts/'run-managed-alpha-qemu.py'))['Guest']
        logfile=out/'boot.serial.log'
        with tempfile.TemporaryDirectory() as temp:
            hardware=['-device','virtio-gpu-pci,xres=1024,yres=768']
            for path, label, _ in disks:
                hardware += ['-drive',f'if=none,id={label},format=raw,file={path},readonly=on',
                             '-device',f'virtio-blk-pci,drive={label},serial={label}']
            guest=Guest(arch,overlay,logfile,Path(temp),hardware,image_format='qcow2',prioritize_os_disk=True)
            try:
                for marker in ['ZUNO_M9 GRUB_SELECT slot=B','ZUNO_M9 HEALTH_FAILED slot=B version=1.3.2 reboot_for_bootloader_fallback=1','ZUNO_M9 GRUB_SELECT slot=A','ZUNO_M9 HEALTHY slot=A version=1.3.1']:
                    guest.wait(marker,keys['disk'],timeout=490)
                    print(arch,marker,flush=True)
                guest.send('stty -echo')
                guest.shutdown('sync; systemctl poweroff')
            finally:
                guest.close()
        serial=logfile.read_bytes()
        assert not any(v.encode() in serial for v in keys.values())
        assert re.findall(rb'ZUNO_M9 GRUB_SELECT slot=([AB])',serial)==[b'B',b'A']
        assert b'HEALTHY slot=B' not in serial and b'CONFIRM_MARKED slot=B' not in serial
        assert serial.count(b'HEALTH_FAILED slot=B')==1 and serial.count(b'M12_ENCRYPTED_STATE_UNLOCKED')==2
        receipt.update(boot_sequence=['B','A'],serial_sha256=sha(logfile),guest_reboot=True)
    else:
        QA['DESKTOP']['run'](arch,parent,overlay,out,image_format='qcow2',expected_slot='A',authorization=checks,
            qa_share=media if phase=='install' else None,profile_disks=disks,shutdown_via_console=True,
            memory_mib=4096 if arch=='amd64' else 3072,vcpus=4 if arch=='amd64' else 2)
    (out/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
    accepted.symlink_to(overlay.name)
    print(arch,phase,'PASS',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arch',choices=('amd64','arm64'))
    parser.add_argument('phase',choices=('before','install','failure','after'))
    parser.add_argument('attempt',type=int)
    run(**vars(parser.parse_args()))
