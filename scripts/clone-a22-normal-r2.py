from pathlib import Path
import subprocess,json
E=Path('evidence/a2.2-r5');rows=[]
for a in ['arm64','amd64']:
 d=Path('build/a22-r4-'+a);p=d/'installed.img';q=d/'normal-r2.img';assert not q.exists();subprocess.run(['cp','-c',str(p),str(q)],check=True);assert q.stat().st_ino!=p.stat().st_ino and q.stat().st_size==p.stat().st_size;q.chmod(0o600);rows.append({'source':str(p.resolve()),'copy':str(q.resolve()),'bytes':q.stat().st_size})
(E/'ordinary-case-copies.json').write_text(json.dumps(rows,indent=2)+'\n')
