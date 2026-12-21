from pathlib import Path
import hashlib,json,subprocess
E=Path('evidence/a2.1-r4');accepted=json.loads(Path('evidence/m15.2-r1/artifact-readback.json').read_text())['files'];rows=[]
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
for a in ['arm64','amd64']:
 d=Path(f'build/a21-r6-{a}')
 while not (d/'tools/session-owner').exists():__import__('time').sleep(1)
 for n,target in [('installed.img','case.img'),('initrd.img','initrd.img')]:
  p=Path(f'build/m152-r1-{a}')/n;r=accepted[str(p.resolve())];assert p.stat().st_size==r['bytes'] and sha(p)==r['sha256'];q=d/target;assert not q.exists();subprocess.run(['cp','-c',str(p),str(q)],check=True);assert sha(q)==r['sha256'];q.chmod(0o600 if target=='case.img' else 0o444);rows.append({'source':str(p.resolve()),'copy':str(q.resolve()),'bytes':r['bytes'],'sha256':r['sha256']})
(E/'input-clones-r6.json').write_text(json.dumps({'result':'verified','files':rows},indent=2)+'\n')
print('A21_INPUT_COPIES_VERIFIED',flush=True)
