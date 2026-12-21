from pathlib import Path
import json,hashlib,sys,stat
E=Path('evidence/a3.2-ab-r1');a=sys.argv[1];d=Path('build/a32ab-r1-'+a);out={}
for c in ['control','update','badhealth']:
 assert json.loads((E/(a+'-'+c+'-runtime.json')).read_text())['result']=='verified';p=d/(c+'.img');p.chmod(0o444)
 with p.open('rb') as f:h=hashlib.file_digest(f,'sha256').hexdigest()
 out[c]={'path':str(p.resolve()),'bytes':p.stat().st_size,'sha256':h,'full_readback':True,'mode':oct(stat.S_IMODE(p.stat().st_mode))};print('AB_FULL_READ',a,c,flush=True)
(E/(a+'-artifact-verification.json')).write_text(json.dumps({'result':'verified','images':out},indent=2)+'\n')
