"""Recover two Personal files from a stopped installation using the signed rescue guest."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile

from test_desktop import chord

scripts = Path(__file__).resolve().parent
native = runpy.run_path(str(scripts/'check-1312-r2-files.py'))
session = native['session']
release, require = session['release'], session['require']
vm = session['retry']['rollback']['trial']['support']
bulk = release['package'].parent/'ZunoOS-1312-r2-file-salvage'
reports = release['evidence']/'offline-file-recovery'
notes = {native['name']: native['replacement'], native['restored']: native['original']}
hashes = {n: hashlib.sha256(text.encode()).hexdigest() for n,text in notes.items()}


def check_notes(guest, directory):
    for name,digest in hashes.items():
        vm['check'](guest, f'cd {directory} && test -f {name} && test ! -L {name} && '
                    f'test "$(stat -c %u:%a {name})" = 996:600 && echo "{digest}  {name}" | sha256sum -c && sha256sum {name}')


def rescue_copy(arch, phase, media, installation, transfer, out, keys):
    export = phase == 'export'
    extras = vm['disk_args'](installation,'qcow2','installed',export)
    extras += vm['disk_args'](transfer,'raw','transfer',not export)
    with tempfile.TemporaryDirectory() as tmp:
        log=Path(tmp)/'boot.log'
        guest=vm['Guest'](arch,media,log,Path(tmp),extras,readonly=True,prioritize_os_disk=True)
        try:
            vm['prompt'](guest)
            vm['check'](guest,'test "$(cat /sys/block/vdb/serial)" = installed; test "$(cat /sys/block/vdc/serial)" = transfer; '
                        f'test "$(blockdev --getro /dev/vdb)" = {int(export)}; test "$(blockdev --getro /dev/vdc)" = {int(not export)}; '
                        'test "$(blockdev --getsize64 /dev/vdc)" = 33554432; mkdir /run/personal-state /run/transfer')
            readonly = '--readonly' if export else ''
            guest.send(f'IFS= read -r key; printf %s "$key" | cryptsetup open {readonly} --key-file - /dev/vdb6 salvage && echo STATE_OPEN; unset key')
            guest.send(keys['recovery' if export else 'disk'])
            guest.wait('STATE_OPEN',timeout=120)
            vm['check'](guest, f'test "$(blockdev --getro /dev/mapper/salvage)" = {int(export)}; '
                        f'mount -t ext4 -o {"ro,noload" if export else "rw"} /dev/mapper/salvage /run/personal-state')
            personal = '/run/personal-state/zuno-user'
            archive = '/run/transfer/Recovered'
            if export:
                check_notes(guest,personal)
                # This disposable raw transfer file was just created and is empty.
                # Avoid requesting a discard on storage that cannot unmap ranges.
                vm['check'](guest,'mkfs.ext4 -q -E nodiscard -L ZUNOFILEQA /dev/vdc; mount -t ext4 /dev/vdc /run/transfer; '
                            f'umask 077; mkdir {archive}')
                for name in notes:
                    vm['check'](guest,f'cp -p {personal}/{name} {archive}/{name}')
                check_notes(guest,archive)
            else:
                vm['check'](guest,'mount -t ext4 -o ro,noload /dev/vdc /run/transfer')
                check_notes(guest,archive)
                # The temporary copy is on the destination filesystem. A hard link
                # publishes it only if that filename is still available.
                stage=personal+'/.salvage-staging'
                vm['check'](guest,f'umask 077; mkdir {stage}')
                for name in notes:
                    vm['check'](guest,f'test ! -e {personal}/{name}; cp -p {archive}/{name} {stage}/{name}; '
                                f'ln {stage}/{name} {personal}/{name}; rm {stage}/{name}')
                vm['check'](guest,f'echo collision-test > {stage}/other; '
                            f'if ln {stage}/other {personal}/{native["name"]}; then exit 1; fi; '
                            f'rm {stage}/other; rmdir {stage}')
                check_notes(guest,personal)
            vm['check'](guest,'cd /; sync; umount /run/transfer; umount /run/personal-state; cryptsetup close salvage')
            guest.shutdown('poweroff -f')
        finally:
            guest.close()
            session['desktop']['host']['previous']['credentials_absent'](log,keys)
            (out/(phase+'.log')).write_bytes(log.read_bytes())


def run(arch,attempt, *, candidate=release, version='1.3.12', location=None, source=None, parent=None,
        expected=None, payload_bytes=0):
    disk_root, report_root = location or (bulk, reports)
    expected = expected or session['authenticated_slot_b_digest'](arch)
    media=candidate['package']/'media'/arch/'managed-alpha-rescue.img'
    manifest=json.loads((candidate['package']/'release-index.json').read_bytes())
    entry,=[r for r in manifest['artifacts'] if r['path']==str(media.relative_to(candidate['package']))]
    require(candidate['sha'](media)==entry['sha256'],'Signed rescue identity')
    source=source or candidate['package'].parent/'ZunoOS-1312-r2-disk-recovery'/arch/'ordinary-1.qcow2'
    parent=parent or session['bulk']/arch/'session-1.qcow2'
    require(all(p.is_file() and not p.stat().st_mode & 0o222 for p in (source,parent)),'Frozen source and target parent')
    keys=json.loads((scripts.parent/'config/c2-credentials.local.json').read_bytes())[arch]
    label=f'restored-{attempt}'
    out=report_root/arch/f'audit-{attempt}'
    out.mkdir(parents=True)
    directory=disk_root/arch
    directory.mkdir(parents=True,exist_ok=True)
    transfer=directory/f'transfer-{attempt}.img'
    with transfer.open('xb') as stream:
        stream.truncate(32*1024**2)
    rescue_copy(arch,'export',media,source,transfer,out,keys)
    transfer.chmod(0o400)
    print(arch,'exported both source files and verified hashes',flush=True)
    target=directory/(label+'.qcow2')
    require(not target.exists(),'New restore disk required')
    subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',parent,target],check=True)
    rescue_copy(arch,'restore',media,target,transfer,out,keys)
    target.chmod(0o400)
    print(arch,'restored from independent read-only media and refused collision',flush=True)

    def reopen(ui):
        native['show_files'](ui)
        for name,content in notes.items():
            chord(ui.q,'ctrl','f')
            ui.q.key('esc')
            chord(ui.q,'ctrl','f')
            ui.event(f'SEARCH bytes={len(name)} matches=1',lambda:ui.type_text(name))
            ui.q.key('ret')
            ui.event(f'DOCUMENT_OPEN bytes={len(content)}',lambda:ui.q.key('ret'))
            native['check_preview'](ui,content,name[:-4])
        ui.q.key('esc')
        ui.q.key('esc')

    boot=f'cold-{attempt}'
    session['desktop']['exercise'](arch,'desktop',boot,label,'reboot',location=(disk_root,report_root),workflow=reopen,
                                  expected_slot='B',expected_version=version,memory_mib=1024)
    trace=(report_root/arch/boot/'boot.log').read_text()
    require(trace.count('GRUB_SELECT slot=B')==1 and 'HEALTH_FAILED' not in trace and 'reboot: Power down' in trace,
            'Ordinary cold boot and shutdown')
    readbacks = []
    for disk in (source, directory/(boot+'.qcow2')):
        actual=session['retry']['rollback']['trial']['hash_root'](disk,directory,payload_bytes,'B')
        readbacks.append(actual)
        require(actual['bytes']==2**30 and actual['partition_sha256']==expected,'Signed B readback')
    (out/'result.json').write_text(json.dumps(dict(architecture=arch,version=version,slot_B_sha256=expected,rescue_sha256=entry['sha256'],
        index_sha256=candidate['sha'](candidate['package']/'release-index.json'),file_sha256=hashes,
        transfer_sha256=candidate['sha'](transfer),owner_uid=996,file_mode='0600'),indent=2)+'\n')
    print(arch,'both restored files reopened on signed B',flush=True)
    return readbacks


def summarize(attempt, *, reports=reports, label='1.3.12 revision 2', version='1.3.12', references=None):
    files=[]
    lines=[f'ZunoOS Managed Alpha {label}', 'Offline recovery of Personal files', '9 December 2026','']
    for arch in release['arches']:
        folder=reports/arch/f'audit-{attempt}'
        result=json.loads((folder/'result.json').read_bytes())
        reference = references[arch] if references is not None else session['authenticated_slot_b_digest'](arch)
        require(result['file_sha256']==hashes and result['slot_B_sha256']==reference,'Verified result')
        lines.extend([f"{arch} QEMU   PASS", 'Signed rescue SHA-256  '+result['rescue_sha256'],
                      'Signed source and final slot B SHA-256  '+result['slot_B_sha256']])
        for path in (folder,reports/arch/f'cold-{attempt}'):
            files.extend(p for p in path.iterdir() if p.is_file())
    lines += ['', 'Each architecture ran two independent offline rescue boots and one ordinary desktop boot.',
              'The first rescue boot attached the original installation read-only, used its enrolled',
              'recovery passphrase and mounted its encrypted data read-only with journal replay disabled.',
              'Two selected notes were copied to a new 32 MiB virtual ext4 transfer disk. The transfer',
              'disk contains plaintext QA files. The second rescue boot had only that read-only transfer',
              'disk and a separate writable installation attached alongside the read-only rescue medium.',
              'It used the target disk passphrase, restored the notes in Personal, and confirmed that',
              'a second file could not replace an occupied name. Exact SHA-256, ownership (UID 996)',
              'and permissions (0600) were verified at source, on transfer and after restoration.','']
    for name,digest in hashes.items():
        lines.append(f'{name}   {digest}')
    lines += ['', f'With transfer and rescue media detached, each target cold-booted signed {version} slot B.',
              'The normal user logged in and opened both notes by filename in Files. Screenshots and',
              'OCR confirmed their distinct expected texts. Both complete source and destination B',
              'partitions matched the authenticated release inventory on each architecture.',
              '', 'Repeating the QEMU recovery',
              '1. Power off the installation and boot the verified rescue image for its architecture.',
              '   Attach the installation read-only and a separate prepared ext4 transfer disk writable.',
              '   Identify both by their assigned serial numbers. Keep their roles distinct.',
              '2. Unlock the installation data partition with the recovery credential using cryptsetup',
              '   open --readonly. Mount the mapped volume with ro,noload. Files in Personal are in',
              '   zuno-user at the root of this mount. Copy the selected regular files with cp -p to',
              '   a new directory on the transfer disk. Compare SHA-256, UID and mode before unmounting.',
              '3. Shut down. Attach the transfer disk read-only to a fresh rescue guest with a separate',
              '   writable target installation. Unlock the target with its own disk passphrase.',
              '   Copy into a private staging directory under its zuno-user. Publish each verified file',
              '   with ln into Personal so an occupied name is refused. Remove the staged link after',
              '   a successful restore. Sync, unmount, detach rescue and transfer, then boot the target.',
              '', 'Scope: two regular files and an intact encrypted filesystem. Both virtual installations',
              'on each architecture share an earlier installation ancestor and QA credentials. This',
              'qualifies the signed rescue shell and native Files for this two-file case. Graphical',
              'restore, damaged storage and cross-account migration remain untested. Disposable media',
              'stayed on Seagate.',
              'Physical ARM64 and overall Beta admission remain pending.',
              '', 'Release-index SHA-256  '+result['index_sha256']]
    report=reports/'Verified-results.txt'
    report.write_text('\n'.join(lines)+'\n')
    files.append(report)
    sums=reports/'Evidence-SHA256SUMS'
    sums.write_text(''.join(f"{release['sha'](p)}  {p.relative_to(reports)}\n" for p in sorted(files)))
    subprocess.run(['shasum','-a','256','--quiet','-c',sums.name],cwd=reports,check=True)
    print(len(files),'files verified')


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arch',choices=['amd64','arm64','summarize'])
    parser.add_argument('attempt',type=int)
    args=parser.parse_args()
    if args.arch=='summarize':
        summarize(args.attempt)
    else:
        run(args.arch,args.attempt)
