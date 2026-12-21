"""Verify the receipts against guest logs, app UI XML, image hashes and disk ancestry."""
from pathlib import Path
from android_systemui_candidate import candidate_dir
import argparse,hashlib,json,re,subprocess
import xml.etree.ElementTree as ET

root=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("--patched", action="store_true")
patched=parser.parse_args().patched
out=(candidate_dir(root/'build') if patched else root/'build/android-startup-after-rollback-r1/revision-2').resolve()
prior=out.parent.with_name('dual-note-auto-rollback-r1')
load=lambda path:json.loads(path.read_bytes())
def sha(path):
    with path.open('rb') as stream: return hashlib.file_digest(stream,'sha256').hexdigest()
def backing(path):
    return Path(json.loads(subprocess.check_output(['qemu-img','info','--output=json',path]))['full-backing-filename']).resolve()

answers={}
for arch,needed in [('amd64',3),('arm64',3 if patched else 2)]:
    work=out/arch
    disk=(out/'embedded-trials'/arch/'failure.qcow2').resolve(strict=True)
    assert backing(backing(disk))==(prior/arch/'install.qcow2').resolve(strict=True)
    log=disk.with_suffix('')/'boot.serial.log'
    receipt=load(log.parent/'receipt.json')
    assert sha(log)==receipt['serial_sha256']
    raw=log.read_bytes()
    assert re.findall(rb'ZUNO_M9 GRUB_SELECT slot=([AB])',raw)==[b'B',b'A']
    assert raw.index(b'HEALTH_FAILED slot=B version=1.3.2')<raw.index(b'reboot: Restarting system')<raw.index(b'GRUB_SELECT slot=A')<raw.index(b'HEALTHY slot=A version=1.3.1')
    note=load(prior/'verified-results.json')['architectures'][arch]['android_note']
    digest=sha(work/'candidate/root.squashfs')
    runs=[]
    for path in sorted(work.glob('cold-*/pass.json')):
        run=load(path)
        if not run['embedded']: continue
        directory=path.parent
        assert run['arch']==arch and run['root_sha256']==digest and run['launcher_sha256']==sha(root/'config/app-profiles/start-android-settings')
        assert backing(directory.with_suffix('.qcow2'))==disk
        if patched:
            assert run['running_systemui_sha256'] == (work/'image/systemui.sha256').read_text().split()[0]
            assert run['running_systemui_sha256'] != 'cfd004cabd71e43930b584faf2f754cbbee9c1febe5ea3e0a142e3400537ea26'
            assert run['systemui_pid_on_ready'].isdecimal()
            if out.name == 'patched-r2':
                assert run['running_launcher_sha256'] == (work/'image/launcher.sha256').read_text().split()[0]

        assert run['notepad']['note']==note and run['notepad']['note_verified_in_reopened_app']
        assert run['notepad']['apk_sha256']=='9184fd374c00d5b1246d0073750e13a9fd759c68fe8e4ba1b73be0c5d2e9b2d0'
        assert run['launch_attempts']==1 and run['system_server']==run['system_server_after'] and not run['anr_before_stop']
        assert not list(directory.glob('*-warning.xml'))
        assert any(n.get('package')=='com.farmerbb.notepad' and n.get('text')==note for n in ET.parse(directory/'reopened-note.xml').iter('node'))
        assert sha(directory/'desktop.serial.log')==load(directory/'runtime.json')['serial_sha256']
        events = [line for line in (directory/'android-events.txt').read_text().splitlines()
                  if re.search(r'\bam_(?:anr|crash)\b|\bwatchdog\s*:', line)]
        assert not any('com.farmerbb.notepad' in event for event in events)
        assert not any('am_anr' in event for event in events)
        runs.append(dict(android_startup_events=events,directory=directory.name,boot_id=run['boot_id'],seconds_to_settings=run['startup_seconds'],seconds_to_reopened_note=run['note_reopened_seconds'],emulator_multiplier=run['multiplier'],shutdown_anr_files=run['anr_files_through_shutdown']))
    expected = {f'cold-{i}' for i in range(2, 2 + needed)}
    assert {item['directory'] for item in runs} == expected
    assert {path.name for path in work.glob('cold-*') if path.is_dir()} == expected
    assert len({r['boot_id'] for r in runs}) == needed
    original = root/'build/desktop-app-integration-r1/r11'/arch/'root.squashfs'
    slot_hashes=load(out/'recovered-slot-hashes.json')[arch]
    assert slot_hashes['A']==digest and slot_hashes['B']==load(prior/'verified-results.json')['architectures'][arch]['signed_root_b_sha256']
    answers[arch]=dict(note_reopen='pass', clean_start='open' if any(r['android_startup_events'] for r in runs) else 'pass',signed_slot_b_sha256=slot_hashes['B'], image_bytes=(work/'candidate/root.squashfs').stat().st_size, prior_image_bytes=original.stat().st_size,engineering_root_sha256=digest,original_note=note,boots=runs,rollback_log=str(log.relative_to(out)))
(out/'verified-results.json').write_text(json.dumps(dict(architectures=answers,physical_arm64='pending'),indent=2)+'\n')
print(json.dumps(answers,indent=2))

if any(result['clean_start'] != 'pass' for result in answers.values()):
    raise SystemExit('Clean Android startup gate remains open. See android_startup_events.')
