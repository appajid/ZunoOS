from pathlib import Path
import hashlib,json
E=Path('evidence/m13-r8');rows={}
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(8*1024**2),b''):h.update(b)
 return h.hexdigest()
for a in ['amd64']:
 for p in [Path(f'build/m13-r8-{a}/reliability.img').resolve(),Path(f'build/m13-r8-{a}/m13-initrd.img').resolve(),Path(f'build/m13-r8-stage-{a}/stage.img').resolve()]:
  h=sha(p);assert h==sha(p);p.chmod(0o444);rows[str(p)]={'bytes':p.stat().st_size,'sha256':h};print('PREPARED_READBACK',p,flush=True)
(E/'prepared-readback.json').write_text(json.dumps({'result':'verified','two_complete_reads':True,'files':rows},indent=2)+'\n')
