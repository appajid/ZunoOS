from pathlib import Path
import hashlib,json,subprocess
E=Path('evidence/a2.2-r2');old=json.loads(Path('evidence/m15.2-r1/artifact-readback.json').read_text())['files'];rows=[]
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
for a in ['arm64','amd64']:
 for profile,names in [(a,['installed.img','initrd.img','desktop-shell.so','keyboard.so']),('stage-'+a,['stage.img'])]:
  src=Path(('build/a22-r1-' if profile.startswith('stage-') else 'build/m152-r1-')+profile);dst=Path('build/a22-r2-'+profile);dst.mkdir(exist_ok=False)
  for n in names:
   p=src/n;q=dst/n;subprocess.run(['cp','-c',str(p),str(q)],check=True);h=sha(q);assert h== (sha(p) if profile.startswith('stage-') else old[str(p.resolve())]['sha256']);q.chmod(0o600 if n.endswith('.img') and n!='initrd.img' else 0o444);rows.append({'source':str(p.resolve()),'clone':str(q.resolve()),'bytes':q.stat().st_size,'sha256':h})
(E/'input-clones.json').write_text(json.dumps({'result':'verified','files':rows},indent=2)+'\n');print('A22_INPUTS_VERIFIED',flush=True)
