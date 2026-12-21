"""Reconcile the guided APK GUI tests and cold boot evidence for both architectures."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET

import apk_note_lifecycle as notes

ROOT = Path(__file__).resolve().parents[1]
BUILD = (ROOT/'build').resolve()
OUT = BUILD/'guided-apk-r1'


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def check(arch, install_label, reboot_label):
    work = OUT/arch
    candidate=json.loads((work/install_label/'pass.json').read_bytes())['candidate']
    root = work/candidate/'root.squashfs'
    root_digest = sha(root)
    parent = BUILD/'guided-7zip-r1/amd64/root.squashfs' if arch=='amd64' else BUILD/'android-systemui-after-rollback-r1/patched-r2/arm64/candidate/root.squashfs'
    records = []
    for phase,label in [('install',install_label),('reboot',reboot_label)]:
        folder = work/label
        run = json.loads((folder/'pass.json').read_bytes())
        vm = json.loads((folder/'runtime.json').read_bytes())
        log = folder/'desktop.serial.log'
        trace = log.read_text(errors='replace')
        assert sha(log)==vm['serial_sha256']
        assert run['app_dp']['smallest']>=600 and run['app_dp']['width']>run['app_dp']['height']
        assert run['runtime_stop_result']=='success' and run['candidate']==candidate
        assert run['visible_changed_pixels']>12000
        assert run['root_sha256']==root_digest and run['phase']==phase and run['architecture']==arch
        assert run['notepad']['apk_sha256']==notes.HASH and notes.PACKAGE+'/' in run['launcher_activity']
        assert trace.index('ZUNO_GUIDED APK_ICON')<trace.index('ZUNO_APK_LAUNCHED')
        for name in ['applications','launched-from-zunoos']:
            assert (folder/(name+'.png')).is_file()
        if phase=='install':
            assert trace.count('ZUNO_GUIDED REVIEW')==2 and trace.count('ZUNO_GUIDED CONFIRMED')==1
            assert trace.index('ZUNO_GUIDED UNSUPPORTED')<trace.index('ZUNO_GUIDED CONFIRMED')<trace.index('ZUNO_APK_INSTALLED')
        else:
            assert run['density_challenge']['input_dpi']==240 and run['density_challenge']['smallest_dp']>=600
            assert run['phone_layout_policy']=='no desktop resize'
            assert 'ZUNO_APK_INSTALLED' not in trace and 'ZUNO_GUIDED CONFIRMED' not in trace
            assert run['notepad']['note_verified_in_reopened_app']
            nodes = list(ET.parse(folder/'reopened-note.xml').iter('node'))
            assert any(n.get('package')==notes.PACKAGE and n.get('text')==run['notepad']['note'] for n in nodes)
            assert (folder/'notepad-reopened.png').is_file()
        def stamp(marker):
            line=next(line for line in trace.splitlines() if re.search(r'^\[\s*[\d.]+\].*: '+re.escape(marker)+r'$',line))
            return float(re.match(r'^\[\s*([\d.]+)\]',line)[1])
        startup=round(stamp('ZUNO_APK_LAUNCHED')-stamp('ZUNO_GUIDED APK_ICON'),1)
        install_time=round(stamp('ZUNO_APK_INSTALLED')-stamp('ZUNO_GUIDED CONFIRMED'),1) if phase=='install' else None
        records.append(dict(label=label,density_challenge=run.get('density_challenge'),icon_to_activity_seconds=startup,install_seconds=install_time,app_dp=run['app_dp'],boot_id=run['boot_id'],encrypted_state_uuid=run['state_uuid'],
                            note=run['notepad']['note'],activity=run['launcher_activity'],serial_sha256=vm['serial_sha256'],
                            guest_ram_mib=vm['guest_memory_mib'],guest_vcpus=vm['guest_vcpus']))
    first,second=records
    assert first['boot_id']!=second['boot_id'] and first['encrypted_state_uuid']==second['encrypted_state_uuid']
    assert first['note']==second['note'] and first['note']
    disk=json.loads(subprocess.check_output(['qemu-img','info','--output=json',work/(reboot_label+'.qcow2')]))
    assert Path(disk['full-backing-filename']).resolve()==(work/(install_label+'.qcow2')).resolve()
    return dict(root_sha256=root_digest,root_delta_bytes=root.stat().st_size-parent.stat().st_size,boots=records)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--amd64',nargs=2,required=True)
    p.add_argument('--arm64',nargs=2,required=True)
    args=p.parse_args()
    results={arch:check(arch,*getattr(args,arch)) for arch in ('amd64','arm64')}
    assert results['amd64']['boots'][0]['note']!=results['arm64']['boots'][0]['note']
    (OUT/'verified-results.json').write_text(json.dumps(dict(package=notes.PACKAGE,version='3.0.6',apk_sha256=notes.HASH,
        result='pass',profiles=results,physical_arm64='pending'),indent=2)+'\n')
    details=[]
    for arch,profile in results.items():
        first,second=profile['boots']
        details.append(f"{arch} | {first['label']} → {second['label']} | saved and reopened {first['note']} | landscape {second['app_dp']['width']} × {second['app_dp']['height']} dp, smallest width {second['app_dp']['smallest']} dp | compressed root delta {profile['root_delta_bytes']:+,} bytes")
        details.append(f"  Guest timings in seconds: install including Android first start {first['install_seconds']}, icon with Android running {first['icon_to_activity_seconds']}, icon after an OS reboot {second['icon_to_activity_seconds']}.")
    (OUT/'Verification.txt').write_text('ZunoOS guided Android installer | engineering candidates\n\n'
        'Notepad 3.0.6 | '+notes.PACKAGE+'\nPublisher APK SHA-256 '+notes.HASH+'\n\n'
        'On each guest Files rejected an altered APK of the same size. A pointer double-click on the genuine APK opened the review. Cancelling left no staged file or launcher registration. A second double-click followed by Install installed the APK in the Android runtime. The worker verified the installed bytes and resolved its launcher activity before publishing the icon.\n\n'
        'The test removed the installer, opened Applications and clicked the Notepad icon. The foreground Android activity belonged to Notepad. The test created a new note using the app’s add button, typed its text and used its Save control. After a full shutdown, a second QEMU boot used the same encrypted state without the APK share. Clicking the ZunoOS icon again opened Notepad. The test selected the saved note and matched the exact text in the app view. The two architectures used independently generated notes.\n\n'
        +'\n'.join(details)+'\n\nTablet and phone behavior\n'
        'Both desktop builds run the app in a landscape freeform window. The effective activity configuration and the two-pane note view were verified. A separate 240 dpi challenge also met the tablet threshold on each architecture. The phone profile bypassed desktop resizing in an isolated policy check. Actual phone UI and physical ARM64 testing remain pending. Each Android app supplies its own adaptive layouts.\n\n'
        'Fixes verified\n'
        'The early activity-only launch could leave the ZunoOS launcher visible while Android reported Notepad in the foreground. The corrected icon uses Waydroid’s app launch on the signed-in session bus. The worker also requests a ready, unfrozen container before bounded package checks. QA checks both the foreground package and the actual QEMU display. The runtime now processes shutdown while its user session is still running. Both final guests reported a successful Android service stop.\n\n'
        'Timing scope\n'
        'Times are guest serial timestamps for these QEMU runs and their host load. Launch timing ends when the worker confirms the resized foreground activity. No physical-device or idle-memory benchmark was performed.\n\nThe existing optional Android images are reused. Runtime builds, UART digests, root digests, Android UI trees and screenshots are retained alongside this report. Qualification covers this specific APK and these QEMU profiles. Physical ARM64 testing is pending.\n')
    print(OUT/'Verification.txt')
