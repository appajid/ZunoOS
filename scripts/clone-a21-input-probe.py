from pathlib import Path
import subprocess,hashlib,json
E=Path('evidence/a2.1-input-r1');old=Path('build/a21-r7-amd64');new=Path('build/a21-input-r1-amd64');new.mkdir(exist_ok=False);(new/'tools').mkdir();(new/'bundles').mkdir()
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
rows=[]
source=old/'case.img';source.chmod(0o444)
for p in [source,old/'initrd.img',old/'observer-initrd.img',*(old/'tools').iterdir()]:
 q=new/('tools' if p.parent.name=='tools' else '')/p.name
 h=sha(p);subprocess.run(['cp','-c',str(p),str(q)],check=True);assert sha(q)==h
 q.chmod(0o600 if p.name=='case.img' else 0o555 if p.stat().st_mode&0o111 else 0o444)
 rows.append({'source':str(p.resolve()),'clone':str(q.resolve()),'sha256':h,'bytes':p.stat().st_size})
(E/'input-ready.json').write_text(json.dumps({'result':'verified','scope':'fresh QEMU cold clone of cleanly stopped R6 x86 case; identical native code and tools; only host input-controller change','files':rows},indent=2)+'\n')
