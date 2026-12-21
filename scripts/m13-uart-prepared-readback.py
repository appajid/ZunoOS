from pathlib import Path
import json,hashlib
E=Path('evidence/m13-r10');old=json.loads(Path('evidence/m13-r9/prepared-readback.json').read_text());assert old['result']=='verified';rows={}
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(8*1024**2),b''):h.update(b)
 return h.hexdigest()
for name,v in old['files'].items():
 if '/m13-r9-stage-amd64/' in name:
  p=Path(name);assert p.stat().st_size==v['bytes'] and p.stat().st_mode&0o222==0;rows[name]=v
for name in ['reliability.img','m13-initrd.img']:
 p=Path('build/m13-r10-amd64',name).resolve();h=sha(p);assert h==sha(p)
 source=str(Path('build/m13-r9-amd64',name).resolve());assert old['files'][source]['sha256']==h
 p.chmod(0o444);rows[str(p)]={'bytes':p.stat().st_size,'sha256':h};print('UART_PREPARED_READBACK',p,flush=True)
assert len(rows)==3
(E/'prepared-readback.json').write_text(json.dumps({'result':'verified','two_complete_reads':True,'stage_reused_from_immutable_R9':True,'files':rows},indent=2)+'\n')
