"""Qualify multilingual Files input and exact cold-boot persistence on the signed desktop."""
import argparse
import json
import os
from pathlib import Path
import re
import runpy
import subprocess

scripts = Path(__file__).resolve().parent
files = runpy.run_path(str(scripts / 'check-1313-files.py'))
keyboard = runpy.run_path(str(scripts / 'check-1312-r2-input.py'))
release, package, require, read, sha = (files[k] for k in ('release', 'package', 'require', 'read', 'sha'))
prior = files['prior']
expected, filename = keyboard['expected'], keyboard['filename']
bulk = package.parent / 'ZunoOS-1313-r1-input'
reports = release['evidence'] / 'multilingual-input'


version = '1.3.13'


def test(arch, verify_saved_run=False):
    index, cms = package / 'release-index.json', package / 'release-index.cms'
    clean = prior['retry']['clean']
    require(sha(index) == clean['index_pin'] and sha(cms) == clean['cms_pin'], 'Reviewed release')
    r = release['r']
    r['verify']['check_index_bytes'](r['openssl'], index.read_bytes(), cms.read_bytes(),
                                     release['trust'], release['enrollment'])
    document = read(index)
    require(document['version'] == version and document['candidate'] == release['candidate'], 'Signed release identity')
    inventory = package / 'inventory/source-inventory.json'
    require(sha(inventory) == document['source_inventory_sha256'], 'Authenticated inventory')
    spec = read(inventory)['architectures'][arch]
    source = read(files['reports'] / arch / 'result.json')
    require(source['architecture'] == arch and source['version'] == version and source['slot'] == 'B' and
            source['index_sha256'] == sha(index) and source['root_readback']['prefix_sha256'] == spec['root_sha256'],
            'Previously verified guest')
    parent = files['disks'] / arch / 'reopen.qcow2'
    directory = bulk / arch
    directory.mkdir(parents=True, exist_ok=True)
    (reports / arch).mkdir(parents=True, exist_ok=True)
    if version == '1.3.16':
        require(parent.is_file() and not parent.stat().st_mode & 0o222 and not parent.is_symlink(),
                'Require frozen Files recovery disk')
    for phase in ('compose', 'reopen'):
        if not verify_saved_run:
            prior['session']['desktop']['exercise'](arch, 'desktop', phase, str(parent.with_suffix('')), 'reboot',
                location=(bulk, reports), workflow=keyboard[phase], expected_slot='B', expected_version=version)
        previous = parent
        parent = directory / (phase + '.qcow2')
        folder = reports / arch / phase
        trace = (folder / 'boot.log').read_text()
        require(trace.count('GRUB_SELECT slot=') == 1 and f'HEALTHY slot=B version={version}' in trace and 'HEALTH_FAILED' not in trace and
                'reboot: Power down' in trace, 'Healthy cold boot and shutdown')
        if version == '1.3.16':
            info = json.loads(subprocess.check_output(['qemu-img', 'info', '--output=json', parent]))
            require(not parent.is_symlink() and not parent.stat().st_mode & 0o222 and
                    Path(info['full-backing-filename']).resolve() == previous.resolve(), 'Frozen overlay chain')
            subprocess.run(['qemu-img', 'check', '-q', '-f', 'qcow2', parent], check=True)
            require('GRUB_SELECT slot=B' in trace and 'LOGIN_ACTIVE' in trace and
                    not any(error in trace for error in ('Kernel panic', 'Oops:', 'oom-kill', 'EXT4-fs error',
                        'SQUASHFS error', 'reboot: Restarting system', 'INSTALL_WORKER_BEGIN')), 'Desktop health')
        print(arch, phase, 'passed', flush=True)
    compose_log = (reports / arch / 'compose' / 'boot.log').read_text()
    selections = re.findall(r'ZUNO_INPUT_SELECTED id=(\d+) saved=1', compose_log)
    require(selections == list('0123450') and 'FILE_ACTION kind=5 ok=1' in compose_log, 'Recorded save')
    require(f'DOCUMENT_OPEN bytes={len(expected)}' in trace and f'SEARCH bytes={len(filename)} matches=1' in trace,
            'Recorded reopen')
    keyboard['audit_text'](arch, parent, folder, candidate=release)
    if version in ('1.3.14', '1.3.16'):
        raw = (folder / 'readback.log').read_bytes()
        require(re.findall(rb'NOTE_UTF8_BEGIN(.*?)NOTE_UTF8_END', raw, re.S) == [expected],
                'Stored note differs from expected UTF-8 bytes')
    measured = re.findall(r'^(?:ZUNO_RESCUE# )?([a-f0-9]{64})  ' + re.escape(filename) + r'$', (folder / 'readback.log').read_text(), re.M)
    require(measured == [keyboard['digest']], 'Independently measured note SHA-256')
    root = prior['retry']['rollback']['trial']['hash_root'](parent, directory, spec['root_bytes'], 'B')
    require(root == source['root_readback'] and root['prefix_sha256'] == spec['root_sha256'], 'Signed slot B')
    release['write'](reports / arch / 'result.json', dict(architecture=arch, version=version, slot='B',
        document=filename, utf8_text=expected.decode(), size_bytes=len(expected), measured_sha256=measured[0],
        root_readback=root, index_sha256=sha(index), cms_sha256=sha(cms)))
    print(arch, 'exact content and signed slot verified', flush=True)


def review_1316(arch, result):
    folder = reports / arch
    source = read(files['reports'] / arch / 'result.json')
    require(result['slot'] == 'B' and result['document'] == filename and result['size_bytes'] == len(expected)
            and result['index_sha256'] == clean['index_pin'] and result['cms_sha256'] == clean['cms_pin']
            and result['root_readback'] == source['root_readback'], 'Signed reference and note identity')
    compose = (folder / 'compose/boot.log').read_text()
    reopen = (folder / 'reopen/boot.log').read_text()
    for log in (compose, reopen):
        require(log.count('GRUB_SELECT slot=') == 1 and 'HEALTHY slot=B version=1.3.16 ' in log
                and 'LOGIN_ACTIVE' in log and 'reboot: Power down' in log
                and 'fsck exited with status code 8' not in log, 'Healthy cold boot')
    requests = compose.split('ZUNO_INPUT_MENU open=1 page=1 field=1')[1:]
    require(len(requests) == 7, 'Six layouts and return to English')
    for selection, segment in zip('0123450', requests):
        response = segment.split(f'ZUNO_INPUT_SELECTED id={selection} saved=1')
        require(len(response) == 2 and f'ZUNO_INPUT_REPLY ok=1 selected={selection} durable=1' in response[1],
                'Layout selection and confirmation ' + selection)
    require('FILE_ACTION kind=5 ok=1' in requests[-1], 'Save after typing')
    start = reopen.index(f'SEARCH bytes={len(filename)} matches=1')
    require(f'DOCUMENT_OPEN bytes={len(expected)}' in reopen[start:] and 'FILE_ACTION kind=5' not in reopen,
            'Reopen the existing document without saving')
    raw = (folder / 'reopen/readback.log').read_bytes()
    require((filename + ': OK').encode() in raw and b'reboot: Power down' in raw,
            'Rescue hash check and shutdown')
    require(re.findall(rb'NOTE_UTF8_BEGIN(.*?)NOTE_UTF8_END', raw, re.S) == [expected]
            and (keyboard['digest'] + '  ' + filename).encode() in raw, 'Exact independent readback')


def summarize():
    lines = [f'ZunoOS {version} | Native Files multilingual input and persistence', '',
             'Both tests used the desktop keyboard menu to enter one sequence in English, Hindi, Telugu,',
             'Tamil, Kannada and Malayalam, preceded by a composed é. The note was saved in Files.',
             'After shutdown and a fresh QEMU boot, Files found the document by filename and reopened it.',
             'The signed rescue guest independently read the powered-off data volume read-only with journal replay disabled.', '']
    visual_hashes = set()
    for arch in release['arches']:
        result = read(reports / arch / 'result.json')
        require(result['architecture'] == arch and result['version'] == version and result['utf8_text'].encode() == expected and
                result['measured_sha256'] == keyboard['digest'], 'Text record')
        if version == '1.3.16':
            review_1316(arch, result)
        if version in ('1.3.14', '1.3.16'):
            import hashlib
            from PIL import Image

            pixels = []
            for screenshot in ('compose/saved.png', 'reopen/reopened.png'):
                with Image.open(reports / arch / screenshot) as image:
                    require(image.size == (1024, 768), 'Expected Files screenshot dimensions')
                    # First line of the note editor, excluding its focus border.
                    line = image.convert('RGB').crop((288, 215, 980, 250))
                    require(any(low != high for low, high in line.getextrema()), 'Empty note preview')
                    pixels.append(line.tobytes())
            require(pixels[0] == pixels[1], 'The reopened text line differs visually')
            visual_hashes.add(hashlib.sha256(pixels[0]).hexdigest())
            lines.append(f'{arch} saved and reopened text line matched, RGB SHA-256 {hashlib.sha256(pixels[0]).hexdigest()}')
        lines.append(f"{arch} QEMU — PASS on slot B, {result['size_bytes']} UTF-8 bytes, SHA-256 {result['measured_sha256']}")
    lines += ['', filename, expected.decode(), '',
              'The payload and full B partition hashes matched their references on both architectures.']
    if version == '1.3.16':
        require(len(visual_hashes) == 1, 'Inconsistent text rendering between architectures')
        for arch in release['arches']:
            log = (reports / arch / 'reopen/readback.log').read_text()
            if 'fsck exited with status code 8' in log:
                require('fsck.ext4: Operation not permitted while trying to open /dev/vda3' in log,
                        'Unexpected filesystem check failure')
                lines.append(f'{arch} rescue logged fsck exit 8 on its own read-only /dev/vda3. The note was read from /dev/vdb6.')
            if 'error: terminal' in log:
                lines.append(f'{arch} rescue logged firmware and serial console warnings before reaching the rescue prompt.')
        lines += ['', '13 December 2026 • Signed Managed Alpha 1.3.16',
                  'Each guest used two vCPUs and 1536 MiB RAM for the desktop boots.',
                  'The test entered unshifted K, D, K per layout, then restored English before saving.',
                  'Each keyboard selection received a durable reply. Neither reopen boot saved the file again.',
                  'Rescue verified the exact UTF-8 bytes and SHA-256 independently on both guests.',
                  'Four desktop boots shut down cleanly. All four QCOW2 overlays passed consistency checks.',
                  'Release index SHA-256  ' + clean['index_pin'], 'CMS SHA-256  ' + clean['cms_pin'],
                  'Test disks  ' + str(bulk), '']
    elif version == '1.3.13':
        lines += ['The host checker was corrected to recognize the rescue prompt before the measured hash.',
                  'Read-only verification was repeated on the same frozen disks after the correction.']
    else:
        lines += ['The initial readback command failed on both guests. The revised check used cat and compared',
                  'the returned bytes on the host, using the same frozen disks.']
    lines.append('Coverage includes one key sequence per layout and one Compose sequence. Physical ARM64 remains pending.')
    (reports / 'Verified-results.txt').write_text('\n'.join(lines) + '\n')
    manifest = reports / 'Evidence-SHA256SUMS'
    evidence = sorted(p for p in reports.rglob('*') if p.is_file() and p != manifest)
    manifest.write_text(''.join(f'{sha(p)}  {p.relative_to(reports)}\n' for p in evidence))
    subprocess.run(['shasum', '-a', '256', '--quiet', '-c', manifest.name], cwd=reports, check=True)
    print(len(evidence), 'evidence files verified')


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=(*release['arches'], 'summarize'))
    parser.add_argument('--verify-saved-run', action='store_true', help='Repeat read-only verification of a completed desktop run')
    parser.add_argument('--version', choices=('1.3.13', '1.3.14', '1.3.16'), default='1.3.13')
    args = parser.parse_args()
    phase, version = args.phase, args.version
    if version in ('1.3.14', '1.3.16'):
        revision = version.replace('.', '')
        retry = prior['retry']
        clean, release, package, _, _ = retry['rollback'][f'clean_{revision}_paths']()
        prior = {**prior, 'retry': {**retry, 'clean': clean}}
        files = {**files, 'disks': package.parent / f'ZunoOS-{revision}-r1-files', 'reports': release['evidence'] / 'native-files'}
        reports = release['evidence'] / 'multilingual-input'
        bulk = package.parent / f'ZunoOS-{revision}-r1-input'
    if version == '1.3.16':
        require(not any(d.is_symlink() for d in (reports, bulk, files['reports'], files['disks'])), 'Gate paths')
        require(sha(files['reports'] / 'Evidence-SHA256SUMS') ==
                '82a2b5fadc586f84a3066788a7b2eb1ecb1725231169f7cdd1613529572641c0', 'Native Files evidence')
        subprocess.run(['shasum', '-a', '256', '--quiet', '-c', 'Evidence-SHA256SUMS'],
                       cwd=files['reports'], check=True)
        require(keyboard['digest'] == 'ce2759c3b62e8328639de548beb6066f9e318362a8f57f0faf0f9770ce0e6106',
                'Reviewed multilingual fixture')
        if phase != 'summarize':
            for path in (reports / phase, bulk / phase):
                require(not path.is_symlink() and path.exists() == args.verify_saved_run, 'Preserve previous run')
            require(not (reports / phase / 'result.json').exists(), 'Preserve verified evidence')
    if phase == 'summarize':
        summarize()
    else:
        test(phase, args.verify_saved_run)
