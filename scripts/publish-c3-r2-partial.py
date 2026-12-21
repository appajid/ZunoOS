from pathlib import Path
import hashlib, json, shutil

repo=Path(__file__).resolve().parents[1]
hd2=Path('/Volumes/Macintosh HD2/ZunoOS/releases')
source=hd2/'C3-r1-partial'
target=hd2/'C3-r2-partial'
assert source.is_dir() and not target.exists()
shutil.copytree(source,target)
files=[
    (repo/'docs/C3-results.txt',target/'docs/C3-results.txt'),
    (repo/'docs/C3-schema-r1-results.txt',target/'docs/C3-schema-r1-results.txt'),
    (repo/'docs/milestones.md',target/'docs/milestones.md'),
    (repo/'evidence/c3-r1/partial-results.json',target/'evidence/c3-r1/partial-results.json'),
]
for p in sorted((repo/'evidence/c3-r1/schema-r1').glob('*')):
    assert p.is_file() and p.name not in ('image-state.json.tmp',)
    files.append((p,target/'evidence/c3-r1/schema-r1'/p.name))
for name in ('prepare-c3-schema-r1.sh','audit-c3-schema-r1.sh','run-c3-schema-r1.py','verify-c3-schema-r1.py'):
    files.append((repo/'scripts'/name,target/'scripts'/name))
for src,dst in files:
    dst.parent.mkdir(parents=True,exist_ok=True)
    shutil.copy2(src,dst)

manifest={}
for p in sorted(target.rglob('*')):
    if not p.is_file() or p.name=='publication-manifest.json': continue
    manifest[str(p.relative_to(target))]=hashlib.sha256(p.read_bytes()).hexdigest()
(target/'publication-manifest.json').write_text(json.dumps({'publication':'C3-r2-partial','status':'partial','files':manifest},indent=2)+'\n')

# Read every published byte back through the mounted HD2 path.
check=json.loads((target/'publication-manifest.json').read_text())['files']
assert set(check)=={str(p.relative_to(target)) for p in target.rglob('*') if p.is_file() and p.name!='publication-manifest.json'}
for name,digest in check.items():
    assert hashlib.sha256((target/name).read_bytes()).hexdigest()==digest,name
assert not any(p.name.endswith(('.img','.qcow2','.key','.pem')) for p in target.rglob('*') if p.is_file())
print(json.dumps({'result':'C3 partial publication copied and read-back verified','destination':str(target),'files':len(manifest),'private_images_or_keys_included':False},indent=2))
