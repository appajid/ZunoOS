from pathlib import Path
import os
import runpy
import shutil
import subprocess

scripts = Path(__file__).resolve().parent
gate = runpy.run_path(str(scripts / 'check-1313-full-personal.py'))
root = gate['reports']
read = gate['base']['read']
require = gate['require']
release = gate['release']
os.umask(0o077)
lines = ['ZunoOS Managed Alpha 1.3.13 | Full Personal storage', '10 December 2026', '',
         'Signed release: data integrity and retry PASS on x86-64 and ARM64 QEMU. The shipped desktop',
         'shows a misleading reason for the refusal. The corrected desktop shell passed on both architectures',
         'as a temporary engineering build. Shipping the correction requires a new signed candidate.', '']
for arch in ('amd64','arm64'):
    entries = []
    for variant in ('', 'engineering-'):
        folder = root / arch / (variant + 'storage-2')
        result = read(root / arch / (variant + 'cold-2/result.json'))
        require(result['engineering_shell'] == bool(variant) and result['architecture'] == arch
                and result['slot'] == 'B' and result['version'] == '1.3.13', 'Identity')
        require(result['note_sha256'] == gate['notes'] and result['full_available_blocks'] == 0
                and result['free_after_bytes'] > 0, 'Save and capacity evidence')
        expected = ('Storage is full. Free some space and save again.' if variant
                    else 'Operation rejected (name invalid or destination exists)')
        require(expected.lower() in ' '.join((folder/'save-refused.txt').read_text().lower().split()), 'Visible diagnostic')
        entries.append(result)
    require(entries[0]['root_readback'] == entries[1]['root_readback'], 'Same release on both test disks')
    binary = gate['bulk'] / arch / 'shell-fix/artifacts/zuno-shell'
    digest = release['sha'](binary)
    require(digest in (root / arch / 'compiler.log').read_text(), 'Build digest')
    lines.extend([arch + ' QEMU, slot B, two vCPUs and 1 GiB RAM',
                  f"  Signed desktop: {entries[0]['free_before_bytes']:,} bytes available before, zero available blocks at refusal,",
                  f"  {entries[0]['free_after_bytes']:,} bytes available after releasing the test reservation.",
                  '  Cold boot reopened both notes. Complete B partition SHA-256  ' + entries[0]['root_readback']['partition_sha256'],
                  f'  Engineering shell: {binary.stat().st_size:,} bytes. SHA-256  ' + digest, ''])
lines += ['Native Files first reopened copper.txt. The harness reserved space only in a disposable guest',
          'overlay on encrypted ext4. With zero unprivileged blocks available, Files refused to save',
          'cedar.txt. The original checksum still matched and no partial cedar.txt remained. After the',
          'test released space, pressing Save again wrote the existing draft without retyping. Both notes',
          'reopened with their expected text and lengths at the next ordinary graphical cold boot.', '']
lines += [name + '  SHA-256  ' + digest for name,digest in gate['notes'].items()]
lines += ['', 'Signed desktop message: “Operation rejected (name invalid or destination exists)”.',
          'Engineering desktop message: “Storage is full. Free some space and save again.”',
          'The correction preserves the errno from open, write or data sync across cleanup. In the',
          'engineering runs a temporary bind mount selected the rebuilt shell for the capacity test.',
          'The following cold boot used the shipped shell. The installed slot was read back in full and',
          'its payload matched the authenticated release inventory for both variants on each architecture.',
          '', 'The first fixture attempted one allocation as large as the reported free space. ext4 refused',
          'that reservation before the desktop was exercised. The accepted run (attempt 2) used smaller',
          'allocations and measured zero available blocks before invoking Save. Attempt 1 logs are retained.',
          '', 'Bulk disks and compiler outputs are on Seagate. Evidence is on Macintosh HD2. This gate',
          'covers Personal file saves under block exhaustion. Optional application-pack sizing, physical',
          'ARM64 testing, and overall Beta admission remain pending.']
(root/'Verified-results.txt').write_text('\n'.join(lines)+'\n')
src = root / 'tested-source'
src.mkdir(exist_ok=True)
for item in [scripts / 'check-1313-full-personal.py', scripts / 'build-full-personal-shell.py', Path(__file__), scripts.parent / 'hardware-native/desktop.cpp']:
    shutil.copyfile(item, src / item.name)
manifest = root / 'Evidence-SHA256SUMS'
evidence = sorted(p for p in root.rglob('*') if p.is_file() and p != manifest)
manifest.write_text(''.join(f"{release['sha'](p)}  {p.relative_to(root)}\n" for p in evidence))
subprocess.run(['shasum','-a','256','--quiet','-c',manifest.name],cwd=root,check=True)
print(len(evidence), 'evidence files verified')
