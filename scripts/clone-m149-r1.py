from pathlib import Path
import subprocess,hashlib,json
E=Path('evidence/m14.9-r1');records=json.loads(Path('evidence/m14.8-r1/artifact-readback.json').read_text())['files'];rows=[]
for a in ['arm64','amd64']:
 d=Path('/Volumes/Macintosh HD2/ZunoOS/build/m149-r1-'+a);d.mkdir(exist_ok=False)
 for c,old in [('candidate','update'),('fallback','badboot')]:
  p=Path(f'build/m148-r1-{a}/{old}.img').resolve();q=d/(c+'.img');assert p.stat().st_mode&0o222==0
  record=records[str(p)];subprocess.run(['cp','-c',str(p),str(q)],check=True);q.chmod(0o600)
  with q.open('rb') as f:h=hashlib.file_digest(f,'sha256').hexdigest()
  assert q.stat().st_size==record['bytes'] and h==record['sha256']
  rows.append({'arch':a,'case':c,'source':str(p),'clone':str(q),'initial_sha256':h,'bytes':q.stat().st_size})
 (E/f'{a}-clones.exit').write_text('0\n')
(E/'input-clones.json').write_text(json.dumps({'result':'verified','clones':rows},indent=2)+'\n');print('M149_CLONES_VERIFIED',flush=True)
