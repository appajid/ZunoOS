"""Exercise the same Notepad installation and encrypted state across three OS boots."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import tempfile

import apk_note_lifecycle as notes

ROOT = Path(__file__).resolve().parents[1]
QA = runpy.run_path(str(ROOT/'scripts/test-third-party-apk.py'))
BASE = (ROOT/'build/notepad-ab-persistence-r1').resolve()
PARENTS = {'seed': None, 'cold': 'seed', 'install': 'seed', 'updated': 'install', 'rollback': 'updated', 'fallback': 'updated-1', 'preflight': None}


def boot(arch, phase, attempt, revision):
    original = BASE/arch
    work = BASE/'revision-2'/arch if revision==2 else original
    if (revision==2 and phase in ('seed','cold','fallback')) or (revision==1 and phase=='preflight'):
        raise ValueError('Phase does not apply to this candidate revision')
    pack = (QA['BUILD']/'r11'/arch/'android.squashfs').resolve(strict=True)
    source_a = QA['BUILD']/'r11'/arch/'root.squashfs'
    if phase == 'fallback':
        previous = work/PARENTS[phase]
        trace = (previous/'desktop.serial.log').read_bytes()
        if b'ZUNO_M9 HEALTH_FAILED slot=B version=1.3.2 reboot_for_bootloader_fallback=1' not in trace:
            raise RuntimeError('Missing failed signed B boot')
        parent = previous.with_suffix('.qcow2').resolve(strict=True)
    elif phase == 'preflight':
        # Engineering boot only. Clone the B-selected disk and replace only its root
        # on this copy. Signed installation must use the separate 'install' phase.
        parent = work/('preflight-input-'+attempt+'.qcow2')
        if parent.exists():
            raise FileExistsError(parent)
        subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',
                        (original/'install-accepted.qcow2').resolve(strict=True),parent], check=True)
        parent.chmod(0o600)
        slot_writer = runpy.run_path(str(ROOT/'scripts/run-rc2-version.py'))['write_root_slot']
        with tempfile.TemporaryDirectory(dir=work) as scratch:
            slot_writer(original/'baseline.raw', work/'root.squashfs', parent, Path(scratch), 'B')
    else:
        parent_dir=original if phase=='install' else work
        parent = work/'baseline.raw' if phase == 'seed' else (parent_dir/(PARENTS[phase]+'-accepted.qcow2')).resolve(strict=True)
    out = work/(phase+'-'+attempt)
    overlay = work/(out.name+'.qcow2')
    if overlay.exists() or out.exists() or (work/(phase+'-accepted.qcow2')).exists():
        raise FileExistsError('Choose a fresh run and retain any accepted result')
    slot = 'B' if phase in ('updated','preflight') else 'A'
    expected_disk = work/'root.squashfs' if slot == 'B' else source_a
    size = expected_disk.stat().st_size
    digest = QA['DESKTOP']['sha'](expected_disk)
    share = work/'media'
    share.mkdir(exist_ok=True)
    if phase=='seed':
        apk=QA['BUILD']/'third-party-apk-r1/media'/QA['APK']
        if QA['DESKTOP']['sha'](apk)!=QA['DIGEST']:
            raise ValueError('Previous APK digest mismatch')
        share=apk.parent
    seed_file=original/'seed-receipt.json'
    baseline=json.loads(seed_file.read_text()) if phase!='seed' else None
    receipt={}
    def exercise(when, q, log, action, wait, login, capture, send, type_text):
        if when=='greeter':
            wait('root@zunoos:/#')
            action('NOTE_AB_READY',lambda:send("stty -echo; printf '\\nNOTE_AB_''READY\\n'"))
            cmd=QA['serial_command'](log,send)
            part='5' if slot=='B' else '4'
            cmd('grep -qw rauc.slot='+slot+' /proc/cmdline && test "$(cat /usr/lib/zunoos/system-version)" = '+('1.3.2' if slot=='B' else '1.3.1'))
            actual=cmd('head -c '+str(size)+' /dev/vda'+part+' | sha256sum',timeout=420).split()[0]
            if actual!=digest:
                raise RuntimeError('Booted partition differs from expected root')
            device=cmd('findmnt -nro SOURCE -T /state/zuno-android')
            if device!='/dev/mapper/zuno-state':
                raise RuntimeError('Unexpected Android storage: '+device)
            uuid=cmd('blkid -s UUID -o value /dev/mapper/zuno-state')
            installation=cmd('cat /state/installation-complete')
            if baseline and (uuid!=baseline['state_uuid'] or installation!=baseline['installation']):
                raise RuntimeError('Encrypted state or installation identity changed')
            receipt.update(slot=slot,os_version=cmd('cat /usr/lib/zunoos/system-version'),root_sha256=actual,
                           state_uuid=uuid,installation=installation)
            if phase=='seed':
                cmd('mkdir -p /run/apk-qa && mount -t 9p -o ro,trans=virtio,version=9p2000.L rc2-qa /run/apk-qa')
            return
        cmd=QA['serial_command'](log,send)
        if phase=='install':
            manifest_sha=hashlib.sha256((work/'update-manifest.raucm').read_bytes()).hexdigest()
            cmd('mount -t 9p -o ro,trans=virtio,version=9p2000.L rc2-qa /state/inbox')
            trace=cmd('/usr/lib/zunoos/zuno-update stage managed-alpha.raucb; rc=$?; while [ "$rc" = 75 ]; do sleep 2; /usr/lib/zunoos/zuno-update stage-status; rc=$?; done; exit "$rc"',timeout=1500)
            audit=trace+'\n'+cmd('journalctl -b --no-pager | grep -E "ZUNO_TRUST VERIFIED|INSTALL_WORKER_COMPLETE" | tail -6',check=False)
            if ('ZUNO_TRUST VERIFIED manifest_sha256='+manifest_sha+' payload_verity=1' not in audit or
                'INSTALL_WORKER_COMPLETE verified_exit=0' not in audit):
                raise RuntimeError('Missing verification evidence from updater')
            root=work/'root.squashfs'
            installed=cmd('head -c '+str(root.stat().st_size)+' /dev/vda5 | sha256sum',timeout=420).split()[0]
            if installed!=QA['DESKTOP']['sha'](root):
                raise RuntimeError('Installed inactive root readback mismatch')
            (out/'update.log').write_text(audit)
            receipt.update(installed_sha256=installed, verified_manifest_sha256=manifest_sha)
        else:
            def choose(index):
                q.key('home')
                for _ in range(index): q.key('right')
                q.key('ret')
            action('ZUNO_DESKTOP PAGE id=4',lambda:choose(4))
            choose(9 if arch=='amd64' else 5)
            if arch=='amd64':
                # Keep a bounded, read-only startup trace for the slower TCG guest.
                send('(for i in 1 2 3; do sleep 180; p=$(systemctl show -p MainPID --value zuno-android-settings.service); '
                     'test "$p" -gt 0 || break; echo ANDROID_STARTUP_SAMPLE; '
                     'grep -E "MemAvailable|SwapFree" /proc/meminfo; '
                     'timeout 6 nsenter -t "$p" -m -n -- lxc-attach -P /var/lib/waydroid/lxc -n waydroid -- '
                     '/system/bin/getprop sys.boot_completed; tail -5 /state/zuno-android/waydroid.log; done) &')
            wait(': ZUNO_ANDROID_SETTINGS_REQUESTED\r',timeout=870)
            send('p=$(systemctl show -p MainPID --value zuno-android-settings.service)')
            send('a() { nsenter -t "$p" -m -n -- lxc-attach -P /var/lib/waydroid/lxc -n waydroid -- /system/bin/env PATH=/system/bin:/system/xbin "$@"; }')
            receipt.update(notes.run(arch,out,cmd,capture,phase='seed' if phase=='seed' else 'read',
                                     expected_note=None if phase=='seed' else baseline['note']))
            if phase=='updated':
                cmd('rauc status mark-active other && systemctl stop rauc.service && sync && grub-editenv /boot-state/grub/grubenv list | grep -Fx "ORDER=A B"')
                receipt['operator_rollback_selected']='A'
        cmd('sync')
    QA['DESKTOP']['run'](arch,parent,overlay,out,image_format='raw' if phase=='seed' else 'qcow2',
        expected_slot=slot,authorization=exercise,qa_share=share,profile_disks=[(pack,'zuno-droidprofile',True)],
        memory_mib=4096 if arch=='amd64' else 3072,vcpus=4 if arch=='amd64' else 2,shutdown_via_console=True)
    (out/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
    (work/(phase+'-receipt.json')).symlink_to(out.name+'/receipt.json')
    (work/(phase+'-accepted.qcow2')).symlink_to(overlay.name)
    print('NOTEPAD_AB_PASS',arch,phase,flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arch',choices=('amd64','arm64'))
    parser.add_argument('phase',choices=tuple(PARENTS))
    parser.add_argument('attempt',type=int)
    parser.add_argument('--revision',type=int,choices=(1,2),default=1)
    args=parser.parse_args()
    boot(args.arch,args.phase,str(args.attempt),args.revision)
