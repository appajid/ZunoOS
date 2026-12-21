from pathlib import Path
import hashlib,json
E=Path('evidence/a2.2-r2');rows={}
for a in ['arm64','amd64']:
 d=Path(f'build/a22-r2-{a}/tools');assert (d/'agent.sh').read_bytes()==Path('tests/a22/agent.sh').read_bytes()
 (E/(a+'-tools-v1.sha256')).write_bytes((d/'SHA256SUMS').read_bytes())
 p=d/'agent.sh';p.chmod(0o755);p.write_bytes(Path('tests/a22/agent-v2.sh').read_bytes());p.chmod(0o555)
 p=d/'SHA256SUMS';p.chmod(0o644);p.write_text(''.join(hashlib.sha256((d/n).read_bytes()).hexdigest()+'  '+n+'\n' for n in ['agent.sh','probe']));p.chmod(0o444)
 rows[a]={'agent_sha256':hashlib.sha256((d/'agent.sh').read_bytes()).hexdigest(),'manifest_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'change':'diagnostic-only prelogin unit condition and explicit launcher kill; no product delta'}
(E/'fixture-v2.json').write_text(json.dumps(rows,indent=2)+'\n')
