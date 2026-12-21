"""Stage verified display roots and independent writable rescue clones for RC2 R3."""
import json
from pathlib import Path
import runpy
import subprocess

HERE = Path(__file__).resolve().parent
auth = runpy.run_path(str(HERE / 'run-rc2-authorization.py'))
sha = auth['sha']
releases = auth['RC1'].parent
r2 = releases / 'Managed-Alpha-1.3.1-QEMU-RC2-R2'
media = auth['signed_r2_evidence']()['architectures']
registry = json.loads((r2/'release-index.json').read_bytes())
artifacts = {item['path']:item['sha256'] for item in registry['artifacts']}
gate = r2.with_name(r2.name+'-Desktop-Accessibility-Gate')
report = json.loads((gate/'desktop-accessibility-results.json').read_bytes())
fixed = {'amd64':'38fefd9aa717d3be801c7942e9d48fcc38ae1ba87169fe123d4fe9ba7b3b37e5',
         'arm64':'797677e1c4b39ea8e923a827aa1488494f668de7a940a23f8e739f94008145b8'}
target = releases.parent / 'build/managed-alpha-rc2-r3'
target.mkdir(mode=0o700)
for arch, root_sha in fixed.items():
    row = report['architectures'][arch]
    assert row['signed_root_sha256'] == media[arch]['updates']['root_sha256']
    assert row['engineering_root_sha256'] == root_sha
    assert {item['profile'] for item in row['runs'] if item['group']=='engineering' and item['result']=='passed'} == {'default','wide','double'}
    work = target/arch
    work.mkdir(mode=0o700)
    root = r2.with_name(r2.name+'-Desktop-Fix-Engineering')/arch/'desktop-fix.squashfs'
    inputs = [(root, 'managed-alpha.squashfs', root_sha)]
    rescue = f'media/{arch}/managed-alpha-rescue.img'
    inputs.append((r2/rescue,'managed-rescue-signing-pending.img',artifacts[rescue]))
    for source, name, digest in inputs:
        clone = work/name
        subprocess.run(['/bin/cp','-c',source,clone],check=True)
        assert sha(clone) == digest, name
        clone.chmod(0o600)
    (work/'expected-root.txt').write_text(root_sha+'  managed-alpha.squashfs\n')
    print(arch, 'R3_STAGED', flush=True)
