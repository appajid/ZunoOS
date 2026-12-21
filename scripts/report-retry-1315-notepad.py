"""Revalidate the signed picker retry using frozen disk ancestry and HD2 evidence."""
import configparser
import hashlib
import json
import os
import re
from pathlib import Path
import runpy
import subprocess

test = runpy.run_path(str(Path(__file__).with_name('retry-signed-1315-notepad.py')))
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
    for value in ('A_TRY=1','B_OK=1','B_TRY=0','RETRY_CONFIG_RESTORED_GRUBENV_UNCHANGED',
                  'STEP_RC=0','reboot: Power down'):
        require(value in prepare, value)
    parent = origin
    for phase in ('recovered','picker','updated','cold'):
        child = folder/(phase+'.qcow2')
        test['check_parent'](child,parent)
        if phase != 'recovered':
            test['check_trace'](arch,phase)
        parent = child
    for screen, expected in (('system','1.3.14 | slot B'),('review','managed-alpha.raucb'),
                             ('installed','Update verified. Your next boot will try the updated slot.')):
        require(expected in (out/'picker'/(screen+'.txt')).read_text()
                and (out/'picker'/(screen+'.png')).stat().st_size>0, 'Picker screen '+screen)
    manifest = work/arch/'update-manifest.raucm'
    cfg = configparser.ConfigParser()
    cfg.read(manifest)
    roots = read(out/'roots.json')
    baseline = read(old/'after.json')
    require(sha(manifest) == proof['manifest_sha256'] and cfg['update']['version']=='1.3.15'
            and cfg['image.rootfs']['sha256']==roots['A']['prefix_sha256']==baseline['A']['prefix_sha256']
            and int(cfg['image.rootfs']['size'])==src['sizes']['A']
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
    for phase in ('updated','cold'):
        trace = (out/phase/'boot.log').read_text(errors='replace')
        def stamp(marker):
            hits = re.findall(r'\[\s*([0-9]+\.[0-9]+)\] android-app\[\d+\]: '+marker,trace)
            require(len(hits)==1,'Expected one launch event per boot')
            return float(hits[0])
        seconds = stamp('ZUNO_APK_LAUNCHED')-stamp('ZUNO_APK_START task=launch')
        require(seconds>0,'Launch order')
        launches.append(f'{seconds:.2f} s')
    row_hash = hashlib.sha256(json.dumps(prior['records'],separators=(',',':')).encode()).hexdigest()
    return [('x86-64' if arch=='amd64' else 'ARM64')+' QEMU   PASS',
            '  Saved note         '+prior['note'],
            '  App launch times   '+' then '.join(launches),
            '  Note rows SHA-256  '+row_hash,
            '  Manifest SHA-256   '+proof['manifest_sha256'],
            '  Signed A SHA-256   '+roots['A']['prefix_sha256'],
            '  Full A SHA-256     '+roots['A']['partition_sha256'],
            '  Full B SHA-256     '+roots['B']['partition_sha256'],
            '  Picker evidence    '+arch+'/picker/review.png and '+arch+'/picker/installed.png',
            '  Reading panes      '+arch+'/updated/opened.png and '+arch+'/cold/opened.png','']


def main():
    os.umask(0o077)
    for directory, digest in ((recovery,test['pin']), (test['signed']['logs'],
            '9c6302a7b2e05072444bfe4459989c290d7051d1ad5d2def69cdd05642e27e07')):
        require(sha(directory/'Evidence-SHA256SUMS')==digest,'Previous evidence pin')
        subprocess.run(['shasum','-a','256','--quiet','-c','Evidence-SHA256SUMS'],cwd=directory,check=True)
    lines = ['ZunoOS Managed Alpha 1.3.15  |  Desktop retry after automatic rollback',
             '13 December 2026  |  QEMU on x86-64 and ARM64','',
             'Both 1.3.14 desktops on recovered slot B submitted the signed update once.',
             'Each updater verified the enrolled manifest and payload, completed the',
             'installation and reported readiness. The bootloader selected A directly',
             'on the next boot and again on a second cold boot. Each boot confirmed',
             '1.3.15 healthy, reached the desktop and shut down cleanly.','',
             'On each A boot, the launcher opened the installed Android Notepad app in',
             'tablet layout. The saved text was visible in the reading pane on all four',
             'launches. No reinstall or manual boot selection was needed.','']
    for arch in ('amd64','arm64'):
        lines.extend(inspect(arch))
    lines.extend(['Verification and scope',
        'The source disks were the frozen 1.3.14 B cold boots after the failed A trial.',
        'On separate child disks, signed rescue removed the A-only test mask, matched',
        'grub.cfg to the pre-fault reference and checked that grubenv was unchanged.',
        'The original recovery disks and signed packages were preserved.','',
        'The signed A hash covers the root image length. Both full root partitions',
        'matched their pre-retry hashes. Signed rescue opened four read-only checkpoints',
        'per guest covering recovered B, the staged update, the first A boot and the',
        'second A boot. SQLite integrity passed at all eight checkpoints. Content and',
        'metadata rows matched the original saved records. The note hashes cover',
        'compact JSON of those rows. Screenshot checks covered the reading pane.','',
        'Launch times use guest log timestamps from the app launch request to',
        'ZUNO_APK_LAUNCHED. They exclude selecting the note. These are individual',
        'observations during functional tests, with no controlled host load.',
        'Android logged unavailable vendor audio and camera services. This gate',
        'covers Notepad text, without testing audio or camera functionality.',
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
