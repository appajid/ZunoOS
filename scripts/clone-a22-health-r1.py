from pathlib import Path
import subprocess,hashlib,json
D=Path('build/a22-health-r1-arm64');D.mkdir(exist_ok=False);src=Path('build/a22-r2-arm64');rows=[]
for old,new in [('installed.img','diagnostic.img'),('initrd.img','initrd.img')]:
 p=src/old;q=D/new;subprocess.run(['cp','-c',str(p),str(q)],check=True);assert p.stat().st_size==q.stat().st_size;q.chmod(0o600 if new.endswith('.img') and new!='initrd.img' else 0o444);rows.append({'source':str(p.resolve()),'copy':str(q.resolve()),'bytes':q.stat().st_size})
(D/'tools').mkdir();(D/'bundles').mkdir()
for src,name in [(Path('tests/a22/health-agent.sh'),'agent.sh'),(Path('build/a22-r2-arm64/tools/probe'),'probe')]:
 q=D/'tools'/name;q.write_bytes(src.read_bytes());q.chmod(0o555)
(D/'tools/SHA256SUMS').write_text(''.join(hashlib.sha256((D/'tools'/n).read_bytes()).hexdigest()+'  '+n+'\n' for n in ['agent.sh','probe']))
Path('evidence/a2.2-health-r1/input-copies.json').write_text(json.dumps(rows,indent=2)+'\n')
