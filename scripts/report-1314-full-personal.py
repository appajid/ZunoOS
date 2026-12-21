"""Bind both guest results and packed roots to the 1.3.14 offline signing request."""
import configparser
import json
import os
from pathlib import Path
import runpy
import subprocess

scripts = Path(__file__).resolve().parent
gate = runpy.run_path(str(scripts/'check-1313-full-personal.py'))
release, require = gate['release'], gate['require']
root = gate['reports'].parents[1]/'full-personal-1314-r1'
kit = root/'Offline-Signing'
sha = release['sha']


def read(path):
    return json.loads(path.read_bytes())


def main():
    os.umask(0o077)
    request = read(kit/'signing-request.json')
    request_hash = sha(kit/'signing-request.json')
    require(request['purpose'] == 'managed-alpha-qemu-full-personal-update' and
            set(request['inputs']) == {f'{a}-update-manifest.raucm' for a in release['arches']} and
            set(request['leaf_der_sha256']) == {'update'}, 'Update-only signing packet')
    subprocess.run(['shasum','-a','256','--quiet','-c','SHA256SUMS'], cwd=kit, check=True)
    trust = scripts.parent/'build/a33-managed-alpha-r1/public/update'
    subprocess.run(['/opt/homebrew/opt/openssl@3/bin/openssl','verify','-x509_strict','-check_ss_sig','-crl_check',
                    '-trusted',trust/'ca.pem','-CRLfile',trust/'crl.pem',trust/'leaf.pem'],check=True)
    runpy.run_path(str(scripts/'report-1313-backup-candidate.py'))['rehearse_refusal'](kit, request_hash)
    lines = ['ZunoOS Managed Alpha 1.3.14 | Files full-storage candidate', '10 December 2026', '',
             'Both candidate desktops passed the full-storage save refusal, retry and cold-boot test.',
             'Each build checked the complete source B partition against the 1.3.13 reference, installed',
             'the previously qualified Files shell and changed the system version to 1.3.14. The builder',
             'compared the repacked filesystem to the intended tree and wrote the result to a test overlay.',
             'Both build VMs completed and powered off. A host variable-name error then interrupted',
             'publication of the HD2 references. After correcting it, we checked each completed root against',
             'its generated manifest before publishing references. Those exact bytes were boot-tested.', '']
    for arch in release['arches']:
        folder = root/arch
        result = read(folder/'cold-1/result.json')
        audit = read(folder/'bundle-audit/verified.json')
        spec = configparser.ConfigParser()
        spec.read(folder/'update-manifest.raucm')
        name = arch+'-update-manifest.raucm'
        image = spec['image.rootfs']
        require(result['version'] == spec['update']['version'] == '1.3.14' and result['slot'] == 'B'
                and result['architecture'] == arch and not result['engineering_shell']
                and result['full_available_blocks'] == 0 and result['free_after_bytes'] > 0
                and result['note_sha256'] == gate['notes'], 'Candidate QEMU run')
        require(sha(kit/name) == request['inputs'][name] == audit['manifest_sha256'] == sha(folder/'update-manifest.raucm')
                and result['root_readback']['prefix_sha256'] == audit['image_sha256'] == image['sha256']
                and (folder/'root.squashfs').stat().st_size == int(image['size']), 'Tested root and reviewed input')
        lines += [arch + ' | two vCPUs, 1 GiB RAM, slot B',
                  '  Cold-booted and packed root SHA-256  '+image['sha256'],
                  '  Root bytes  '+image['size'],
                  '  Manifest SHA-256  '+request['inputs'][name],
                  '  Construction bundle SHA-256  '+audit['bundle_sha256'],
                  '  Available bytes before reservation  '+str(result['free_before_bytes']),
                  '  Available bytes after release  '+str(result['free_after_bytes']), '']
    lines += ['In each guest, native Files reopened copper.txt. With zero available storage blocks, Save',
              'displayed “Storage is full. Free some space and save again.” The original file hash matched',
              'and no partial cedar.txt existed. Releasing the test reservation and pressing Save again',
              'wrote the existing draft with the expected hash. An ordinary cold boot reopened both notes',
              'with their expected text and lengths. The shell ran from the candidate SquashFS.', '']
    lines.extend(name+'  '+digest for name,digest in gate['notes'].items())
    lines += ['', 'A separate signed rescue guest on each architecture verified the construction bundle verity',
              'tree and the root inside the bundle. The manifest and the bytes booted in QEMU identify',
              'the same root. The construction envelope is for pre-signing tests only.',
              '', 'Offline kit checks passed. A public-only rehearsal reached the confirmation prompt and',
              'cancelled cleanly. A changed manifest was rejected. Production signing, signed update',
              'installation and rollback, physical ARM64, and overall Beta admission remain pending.',
              '', 'Signing request SHA-256  '+request_hash,
              'Bulk images  '+str(gate['bulk'].parent/'ZunoOS-full-personal-1314-r1')]
    (root/'Verified-results.txt').write_text('\n'.join(lines)+'\n')
    sums = root/'Evidence-SHA256SUMS'
    files = sorted(p for p in root.rglob('*') if p.is_file() and not p.is_symlink() and p != sums)
    sums.write_text(''.join(f'{sha(p)}  {p.relative_to(root)}\n' for p in files))
    subprocess.run(['shasum','-a','256','--quiet','-c',sums.name],cwd=root,check=True)
    print(len(files), 'files verified. Request',request_hash)


if __name__ == '__main__':
    main()
