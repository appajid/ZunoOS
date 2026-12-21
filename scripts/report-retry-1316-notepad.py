"""Revalidate the signed picker retry using frozen disk ancestry and HD2 evidence."""
import configparser
import hashlib
import json
import os
import re
from pathlib import Path
import runpy
import subprocess

test = runpy.run_path(str(Path(__file__).with_name('retry-signed-1316-notepad.py')))
logs, disks, recovery, work, sha, read, require = (
    test[k] for k in ('logs','disks','recovery','work','sha','read','require'))


def inspect(arch):
    out, folder, old = logs/arch, disks/arch, recovery/arch
    src = read(old/'source.json')
    proof = src['proof']
    origin = test['rollback']['disks']/arch/'cold.qcow2'
    require(read(out/'parent.json') == dict(recovered=str(origin), reference=src['source'],
            recovery_pin=test['pin']), 'Different parent')
    prepare = (out/'prepare.log').read_text(errors='replace')
    for value in ('ORDER=B A','B_OK=1','B_TRY=1','A_OK=1','A_TRY=0','RETRY_CONFIG_RESTORED_GRUBENV_UNCHANGED',
                  'STEP_RC=0','reboot: Power down'):
        require(value in prepare, value)
    parent = origin
    for phase in ('recovered','picker','updated','cold'):
        child = folder/(phase+'.qcow2')
        test['check_parent'](child,parent)
        if phase != 'recovered':
            test['check_trace'](arch,phase)
        parent = child
    for screen, expected in (('system','1.3.15 | slot A'),('review','managed-alpha.raucb'),
                             ('installed','Update verified. Your next boot will try the updated slot.')):
        require(expected in (out/'picker'/(screen+'.txt')).read_text()
                and (out/'picker'/(screen+'.png')).stat().st_size>0, 'Picker screen '+screen)
    manifest = work/arch/'update-manifest.raucm'
    cfg = configparser.ConfigParser()
    cfg.read(manifest)
    roots = read(out/'roots.json')
    baseline = read(old/'after.json')
    require(test['signed']['check_proof'](arch)==proof and sha(manifest) == proof['manifest_sha256'] and cfg['update']['version']=='1.3.16'
            and cfg['image.rootfs']['sha256']==roots['B']['prefix_sha256']==baseline['B']['prefix_sha256']
            and int(cfg['image.rootfs']['size'])==src['sizes']['B']
            and roots==baseline, 'Signed image or full partition mismatch')
    prior = read(old/'note-records.json')['cold']
    records = read(out/'note-records.json')
    require(set(records)=={'seed','staged','updated','cold'} and all(v==prior for v in records.values())
            and prior==read(test['signed']['logs']/arch/'note-records.json')['seed']
            and any(k=='NoteContents' and row[1]==prior['note'] for k,row in prior['records']),
            'Note changed since original install')
    audit = (out/'notepad-audit.log').read_text(errors='replace')
    require(audit.count('POINT_OPEN')==4 and 'reboot: Power down' in audit,'Incomplete audit')
    launches = []
    panes = {}
    for phase in ('updated','cold'):
        profile=read(out/phase/'qemu-profile.json')
        require(profile['arch']==arch and profile['vcpus']==4 and profile['memory_mib']==4096,'QEMU configuration')
        screen=out/phase/'opened.png'
        panes[phase]=dict(
            verified_note=prior['note'],
            area=[345,120,997,235],
            screenshot_sha256=test['retention']['visible'](screen, prior['note'],(345,120,997,235)))
        trace = (out/phase/'boot.log').read_text(errors='replace')
        def stamp(marker):
            hits = re.findall(r'\[\s*([0-9]+\.[0-9]+)\] android-app\[\d+\]: '+marker,trace)
            require(len(hits)==1,'Expected one launch event per boot')
            return float(hits[0])
        seconds = stamp('ZUNO_APK_LAUNCHED')-stamp('ZUNO_APK_START task=launch')
        require(seconds>0,'Launch order')
        launches.append(f'{seconds:.2f} s')
    row_hash = hashlib.sha256(json.dumps(prior['records'],separators=(',',':')).encode()).hexdigest()
    (out/'continuity.json').write_text(json.dumps(dict(
        reading_panes=panes, note_rows_sha256=row_hash, recovered_disk=str(origin),
        update=proof, recovery_evidence_sha256=test['pin']), indent=2)+'\n')
    return [('x86-64' if arch=='amd64' else 'ARM64')+' QEMU   PASS',
            '  Saved note         '+prior['note'],
            '  App launch times   '+' then '.join(launches),
            '  Note rows SHA-256  '+row_hash,
            '  Manifest SHA-256   '+proof['manifest_sha256'],
            '  Signed B SHA-256   '+roots['B']['prefix_sha256'],
            '  Full B SHA-256     '+roots['B']['partition_sha256'],
            '  Full A SHA-256     '+roots['A']['partition_sha256'],
            '  Picker evidence    '+arch+'/picker/review.png and '+arch+'/picker/installed.png',
            '  Reading panes      '+arch+'/updated/opened.png and '+arch+'/cold/opened.png','']


def main():
    os.umask(0o077)
    for directory, digest in ((recovery,test['pin']), (test['signed']['logs'],
            'ea56dbd82f3f3e4c0cac30da435a37f07aad7eedd31849d4b8ae02a54afa4830')):
        require(sha(directory/'Evidence-SHA256SUMS')==digest,'Previous evidence pin')
        subprocess.run(['shasum','-a','256','--quiet','-c','Evidence-SHA256SUMS'],cwd=directory,check=True)
    lines = ['ZunoOS Managed Alpha 1.3.16  |  Desktop retry after automatic rollback',
             '13 December 2026  |  QEMU on x86-64 and ARM64','',
             'Both 1.3.15 desktops on recovered slot A submitted the signed update once.',
             'Each updater verified the enrolled manifest and payload, completed the',
             'installation and reported readiness. The bootloader selected B directly',
             'on the next boot and again on a second cold boot. Each boot confirmed',
             '1.3.16 healthy, reached the desktop and shut down cleanly.','',
             'On each B boot, the launcher opened the installed Android Notepad app in',
             'tablet layout. The saved text was visible in the reading pane on all four',
             'launches. No reinstall or manual boot selection was needed.','']
    for arch in ('amd64','arm64'):
        lines.extend(inspect(arch))
    lines.extend(['Verification and scope',
        'The source disks were the frozen 1.3.15 A cold boots after the failed B trial.',
        'On separate child disks, signed rescue removed the B-only test mask, matched',
        'grub.cfg to the pre-fault reference and checked that grubenv was unchanged.',
        'The original recovery disks and signed packages were preserved.','',
        'The signed B hash covers the root image length. Both full root partitions',
        'matched their pre-retry hashes. Signed rescue opened four read-only checkpoints',
        'per guest covering recovered A, the staged update, the first B boot and the',
        'second B boot. SQLite integrity passed at all eight checkpoints. Content and',
        'metadata rows matched the original saved records. The note hashes cover',
        'compact JSON of those rows. Each continuity.json links the checked reading',
        'panes to their screenshots and saved records. Full-screen OCR sometimes',
        'misread east as gest. The reading pane was checked independently.','',
        'Launch times use guest log timestamps from the app launch request to',
        'ZUNO_APK_LAUNCHED. They exclude selecting the note. These are individual',
        'observations during functional tests, with no controlled host load.',
        'Both Notepad guests used four virtual CPUs and 4096 MiB of memory.',
        'The rescue media were attached read-only. The automatic filesystem check',
        'on the rescue root could not run in write mode. The separate read-only',
        'checkpoint audits used the installed data partitions.','',
        'The earlier x86-64 pre-signing kernel panic remains an open Beta issue.',
        'Physical ARM64 testing remains pending. Large QEMU disks are on Seagate.',
        str(disks)])
    (logs/'Verified-results.txt').write_text('\n'.join(lines)+'\n')
    sums = logs/'Evidence-SHA256SUMS'
    files = sorted(p for p in logs.rglob('*') if p.is_file() and not p.is_symlink()
                   and p!=sums and p.name!='.DS_Store')
    sums.write_text(''.join(f'{sha(p)}  {p.relative_to(logs)}\n' for p in files))
    subprocess.run(['shasum','-a','256','--quiet','-c',sums.name],cwd=logs,check=True)
    print(len(files),'files verified',sha(sums))


if __name__=='__main__':
    main()
