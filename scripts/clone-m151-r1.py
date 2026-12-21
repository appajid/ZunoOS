from pathlib import Path
import json,subprocess,hashlib
E=Path('evidence/m15.1-r1');accepted=json.loads(Path('evidence/m14.10-r2/artifact-readback.json').read_text())['files'];rows=[]
for a in ['arm64','amd64']:
 for suffix,files in [(a,['installed.img','initrd.img','desktop-shell.so','zuno-update','runtime-probe']),('stage-'+a,['stage.img'])]:
  old=Path('/Volumes/Macintosh HD2/ZunoOS/build/m1410-r2-'+suffix);new=old.with_name('m151-r1-'+suffix);new.mkdir(exist_ok=False)
  for n in files:
   p=old/n;q=new/n;record=accepted[str(p)];subprocess.run(['cp','-c',str(p),str(q)],check=True);q.chmod(0o600 if n.endswith('.img') and n!='initrd.img' else 0o555 if p.stat().st_mode&0o111 else 0o444)
   with q.open('rb') as f:h=hashlib.file_digest(f,'sha256').hexdigest()
   assert h==record['sha256'] and q.stat().st_size==record['bytes'];rows.append({'source':str(p),'clone':str(q),'sha256':h,'bytes':q.stat().st_size})
(E/'input-clones.json').write_text(json.dumps({'result':'verified','clones':rows},indent=2)+'\n');print('M1410_INPUT_CLONES_VERIFIED',flush=True)
