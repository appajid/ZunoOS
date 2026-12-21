from pathlib import Path
import subprocess,hashlib,json
E=Path('evidence/a2.1-r6');old=Path('build/a21-input-r1-amd64');new=Path('build/a21-r9-amd64');new.mkdir(exist_ok=False);(new/'tools').mkdir();(new/'bundles').mkdir()
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
rows=[];source=old/'case.img';source.chmod(0o444)
for p in [source,old/'initrd.img',old/'observer-initrd.img',*(old/'tools').iterdir()]:
 if p.name in ['agent.sh','SHA256SUMS']:continue
 q=new/('tools' if p.parent.name=='tools' else '')/p.name;h=sha(p);subprocess.run(['cp','-c',str(p),str(q)],check=True);assert sha(q)==h;q.chmod(0o600 if p.name=='case.img' else 0o555 if p.stat().st_mode&0o111 else 0o444);rows.append({'source':str(p.resolve()),'clone':str(q.resolve()),'sha256':h,'bytes':p.stat().st_size})
p=Path('tests/a2/agent-r9.sh');q=new/'tools/agent.sh';q.write_bytes(p.read_bytes());q.chmod(0o555);rows.append({'source':str(p),'clone':str(q.resolve()),'sha256':sha(q),'change':'diagnostic-only /proc process barrier, no pgrep dependency'})
p=new/'tools/SHA256SUMS';p.write_text(''.join(sha(q)+'  '+q.name+'\n' for q in sorted(p.parent.iterdir()) if q.name!='SHA256SUMS'));p.chmod(0o444)
(E/'runtime-ready-r9.json').write_text(json.dumps({'result':'verified','source':'cleanly stopped input-probe case; exact unchanged native binaries and installed payload','files':rows,'controller_sha256':sha(Path('scripts/run-a21-r9.py'))},indent=2)+'\n')
