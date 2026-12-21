from pathlib import Path
import json,hashlib,subprocess
E=Path('evidence/m15.2-r1');accepted=json.loads(Path('evidence/m15.1-r6/artifact-readback.json').read_text())['files'];rows=[]
for a in ['arm64','amd64']:
 for suffix,names in [(a,['installed.img','initrd.img','desktop-shell.so','zuno-update','runtime-probe','zuno-controls','keyboard.so','controls-probe','observer-initrd.img']),('stage-'+a,['stage.img'])]:
  old=Path('build/m151-r6-'+suffix);d=Path('build/m152-r1-'+suffix);d.mkdir(exist_ok=False)
  for n in names:
   p=old/n;q=d/n;subprocess.run(['cp','-c',str(p),str(q)],check=True)
   r=accepted[str(p.resolve())]
   with q.open('rb') as f:h=hashlib.file_digest(f,'sha256').hexdigest()
   assert h==r['sha256'] and q.stat().st_size==r['bytes'];q.chmod(0o600 if n in ['installed.img','stage.img'] else 0o555 if p.stat().st_mode&0o111 else 0o444)
   rows.append({'source':str(p.resolve()),'clone':str(q.resolve()),'sha256':h,'bytes':r['bytes']})
  if suffix==a:
   (d/'bundles').mkdir();(d/'tools').mkdir()
   for p in (old/'tools').iterdir():
    q=d/'tools'/p.name;subprocess.run(['cp','-c',str(p),str(q)],check=True);assert q.read_bytes()==p.read_bytes();q.chmod(0o555 if p.stat().st_mode&0o111 else 0o444)
(E/'input-clones.json').write_text(json.dumps({'result':'verified','files':rows},indent=2)+'\n');print('M152_INPUT_CLONES_PASS',flush=True)
