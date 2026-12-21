from pathlib import Path
import json,hashlib,sys,time
E=Path('evidence/a3.2-statecut-r1');a=sys.argv[1];assert a in ['arm64','amd64'];d=Path('build/a32state-r1-'+a);out={}
for m in ['cut','retry','normal','cold']:assert json.loads((E/(a+'-'+m+'-runtime.json')).read_text())['result']=='verified'
end=time.monotonic()+2400
while True:
 try:
  if json.loads((E/(a+'-replay-audit.json')).read_text())['result']=='verified':break
 except (OSError,ValueError):pass
 assert time.monotonic()<end;time.sleep(1)
for n in ['interrupted.img.partial','state-replay.img','installed.img','normal.img']:
 p=d/n;p.chmod(0o400 if n.endswith('.partial') else 0o444)
 with p.open('rb') as f:h=hashlib.file_digest(f,'sha256').hexdigest()
 out[n]={'path':str(p.resolve()),'bytes':p.stat().st_size,'sha256':h,'full_readback':True}
 print('SPACE_ARTIFACT_READ',a,n,flush=True)
assert out['interrupted.img.partial']['sha256']==json.loads((E/(a+'-cut-runtime.json')).read_text())['partial_sha256']==json.loads((E/(a+'-retry-runtime.json')).read_text())['partial_sha256']
for n in ['cut-stage.img','retry-stage.img']:(d/n).chmod(0o444)
(E/(a+'-artifact-verification.json')).write_text(json.dumps({'result':'verified','artifacts':out,'partial_unchanged':True,'stages_frozen_not_independently_fsck_qualified':True},indent=2)+'\n')
