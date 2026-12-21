from pathlib import Path
import sys,json,hashlib
E=Path('evidence/a3.2-crypt-r1');a=sys.argv[1];assert a in ['arm64','amd64'];d=Path('build/a32crypt-r1-'+a);out={}
for m in ['keyfail','headerfail','retry','normal','cold']:assert json.loads((E/(a+'-'+m+'-runtime.json')).read_text())['result']=='verified'
for n in ['keyfail.img.partial','headerfail.img.partial','installed.img','normal.img']:
 p=d/n;p.chmod(0o400 if n.endswith('.partial') else 0o444)
 with p.open('rb') as f:h=hashlib.file_digest(f,'sha256').hexdigest()
 out[n]={'path':str(p.resolve()),'bytes':p.stat().st_size,'sha256':h,'full_readback':True};print('CRYPT_ARTIFACT_READ',a,n,flush=True)
for mode in ['keyfail','headerfail']:
 assert out[mode+'.img.partial']['sha256']==json.loads((E/(a+'-'+mode+'-runtime.json')).read_text())['partial_sha256']==json.loads((E/(a+'-retry-runtime.json')).read_text())['retained_hashes'][mode]
 assert not (d/(mode+'.img')).exists() and not (d/(mode+'.luks-header')).exists()
for m in ['keyfail','headerfail','retry']:(d/(m+'-stage.img')).chmod(0o444)
(E/(a+'-artifact-verification.json')).write_text(json.dumps({'result':'verified','artifacts':out,'failed_partials_unchanged':True,'stages_frozen_not_independently_fsck_qualified':True},indent=2)+'\n')
