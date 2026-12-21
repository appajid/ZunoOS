"""Publish the offline index signer after both RC2 revision 2 package verifications."""
import json
from pathlib import Path
import runpy
import shlex
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = runpy.run_path(str(ROOT / 'scripts/finalize-managed-alpha-rc2-r2.py'))
RELEASES, NAME, CANDIDATE, ENROLLMENT, ARCHES, file_sha, put = (
    PACKAGE[k] for k in ('RELEASES', 'NAME', 'CANDIDATE', 'ENROLLMENT', 'ARCHES', 'file_sha', 'put'))
EVIDENCE = ROOT / 'evidence/managed-alpha-rc2-r2-index-preflight'
TARGET = RELEASES / f'{NAME}-Index-Offline-Signing'
PUBLIC_TRUST = RELEASES / 'A3.3-alpha-production-enrollment-r1/public-enrollment'
OUTPUT = RELEASES.parent / 'managed-alpha-rc2-r2-public-index.cms'
PYTHON = '/opt/homebrew/bin/python3'


def read_verified():
    package = RELEASES / NAME
    index_file = package / 'release-index.json'
    index = json.loads(index_file.read_text())
    digest = file_sha(index_file)
    record = json.loads((EVIDENCE / 'verification.json').read_text())
    assert record['phase'] == 'preflight' and record['signature_sha256'] is None
    assert digest == record['index_sha256'] and record['candidate'] == index['candidate'] == CANDIDATE
    assert record['physical_arm64'] == 'pending' and index['enrollment_sha256'] == ENROLLMENT
    assert file_sha(PUBLIC_TRUST / 'enrollment.txt') == ENROLLMENT
    assert not (package / 'release-index.cms').exists()
    assert [entry['arch'] for entry in record['targets']] == list(ARCHES)
    for entry in record['targets']:
        arch = entry['arch']
        log = EVIDENCE / f'{arch}.serial.log'
        assert file_sha(log) == entry['serial_sha256']
        lines = set(log.read_bytes().splitlines())
        required = {'release-index.json: OK', '/mnt/enrolled-public/bootstrap/leaf.pem: OK',
                    f'ZUNO_RC2_R2_WAITING_FOR_PRODUCTION_SIGNATURE {arch}',
                    f'ZUNO_RC2_R2_CONTENT_VERIFIED {arch} preflight', 'ZUNO_RC1_EXIT=0'}
        required.update(f"{row['path']}: OK" for row in index['artifacts'] if row['arch'] in ('all', arch))
        assert {line.encode() for line in required} <= lines, arch
    return index_file, digest, len(index['artifacts'])


def instructions(digest):
    args = [
        '--candidate rc2-r2',
        '--index release-index.json',
        f'--enrollment {shlex.quote(str(PUBLIC_TRUST))}',
        '--custody "/Volumes/ZunoOS Keys/ZunoOS-Alpha"',
        f'--output {shlex.quote(str(OUTPUT))}',
        f'--expected-index-sha256 {digest}',
        f'--expected-enrollment-sha256 {ENROLLMENT}',
    ]
    continuation = ' ' + chr(92) + '\n  '
    command = continuation.join([f'{PYTHON} sign-managed-alpha-index-offline.py', *args])
    return f'''ZunoOS Managed Alpha 1.3.1 QEMU RC2 revision 2
Offline release index signing
25 November 2026

Reviewed SHA-256
----------------
{digest}  release-index.json
{ENROLLMENT}  enrollment.txt

1. Disconnect the signing Mac from the network. Keep Macintosh HD2
   connected. Attach Seagate and mount the original encrypted ZunoOS Keys
   image in Finder.

2. Open Terminal, change to the kit directory and check its files.

   cd {shlex.quote(str(TARGET))}
   /usr/bin/shasum -a 256 -c SHA256SUMS

3. Compare the index SHA-256 above with the independently recorded digest.
   Run this command from the kit directory.

{command}

4. Type SIGN-RC2-R2 at the confirmation prompt. Enter the original
   bootstrap leaf passphrase (#6) at the hidden passphrase prompt.
   The signer verifies its CMS against the enrolled public certificate
   and writes this public file:

   {OUTPUT}

5. Eject the mounted key image and Seagate before reconnecting the
   network. Leave the public CMS on Macintosh HD2 and report the public
   signature SHA-256 from Terminal for independent verification.

This request signs the release index. The four media signatures have
already been verified. Alpha admission and physical ARM64 testing remain
pending.
'''


def main():
    assert not TARGET.exists() and not OUTPUT.exists()
    index_file, digest, count = read_verified()
    with tempfile.TemporaryDirectory(prefix='.rc2-r2-index-', dir=RELEASES) as temp:
        stage = Path(temp) / TARGET.name
        stage.mkdir()
        for name, source in (
            ('release-index.json', index_file),
            ('sign-managed-alpha-index-offline.py', ROOT / 'scripts/sign-managed-alpha-rc1-index-offline.py'),
            ('verify-managed-alpha-release.py', ROOT / 'scripts/verify-managed-alpha-release.py'),
            ('source-inventory.json', index_file.parent / 'inventory/source-inventory.json'),
            ('evidence/verification.json', EVIDENCE / 'verification.json'),
            *((f'evidence/{arch}.serial.log', EVIDENCE / f'{arch}.serial.log') for arch in ARCHES),
        ):
            put(stage, name, source.read_bytes())
        put(stage, 'Offline-Signing-Instructions.txt', instructions(digest).encode())
        put(stage, 'QEMU-Preflight-Results.txt', f'''ZunoOS Managed Alpha 1.3.1 QEMU RC2 revision 2
Release index preflight
25 November 2026

Both x86-64 and ARM64 guests verified the frozen release index and
enrolled bootstrap chain, code-signing purpose and CRL. Both read the
package and public trust through read-only mounts with networking disabled.
Each verified its update bundle, rescue image and shared support files.
Together they verified all {count} artifacts. The four media hashes match
the previously tested signed A/B and rescue artifacts. These package
checks did not rerun installation or change the candidate payload.

Index SHA-256
{digest}

The review package is saved at:
{index_file.parent}

Offline production index signing and signed-index verification are
pending. Alpha admission remains blocked. Physical ARM64 remains pending.
'''.encode())
        put(stage, 'SHA256SUMS', ''.join(
            f'{file_sha(file)}  {file.relative_to(stage).as_posix()}\n'
            for file in sorted(stage.rglob('*')) if file.is_file()
        ).encode())
        subprocess.run(['/usr/bin/shasum', '-a', '256', '-c', 'SHA256SUMS'], cwd=stage, check=True)
        assert not TARGET.exists()
        stage.rename(TARGET)
    assert file_sha(TARGET / 'release-index.json') == digest
    print(TARGET)


if __name__ == '__main__':
    main()
