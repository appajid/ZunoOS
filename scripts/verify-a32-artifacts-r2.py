from pathlib import Path
import json,hashlib,os,sys
E=Path('evidence/a3.2-r2');out={}
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
arches=sys.argv[1:] or ['arm64','amd64'];assert all(a in ['arm64','amd64'] for a in arches)
for a in arches:
 d=Path('build/a32-r2-'+a)
 for mode in ['cut','retry','normal','cold']:assert json.loads((E/(a+'-'+mode+'-runtime.json')).read_text())['result']=='verified'
 assert not (d/'interrupted.img').exists() and not (d/'installed.img.partial').exists()
 for name in ['installed.img','normal.img','interrupted.img.partial','snapshot-before-format.partial','snapshot-before-recovery-key.partial','snapshot-before-publication.partial','cut-stage.img','retry-stage.img']:
  p=d/name;mode=0o400 if name.endswith('.partial') else 0o444;p.chmod(mode);first=sha(p);second=sha(p);assert first==second
  out[a+'-'+name]={'path':str(p.resolve()),'bytes':p.stat().st_size,'sha256':first,'two_full_reads_equal':True,'mode':oct(p.stat().st_mode&0o777)}
 cut=json.loads((E/(a+'-cut-runtime.json')).read_text());assert out[a+'-interrupted.img.partial']['sha256']==cut['retained_partial_sha256']==out[a+'-snapshot-before-publication.partial']['sha256']
 assert (d/'installed.luks-header').stat().st_mode&0o777==0o600
 print('A32_ARTIFACT_READBACK_PASS',a,flush=True)
(E/('artifact-verification'+('-'+arches[0] if len(arches)==1 else '')+'.json')).write_text(json.dumps({'result':'verified','artifacts':out,'partial_final_names_absent':True,'late_snapshot_matches_retained_partial':True},indent=2)+'\n')
