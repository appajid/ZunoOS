from pathlib import Path
import json,hashlib,datetime
E=Path('evidence/a2.1-r4')
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
a=json.loads((E/'functional-audit.json').read_text());b=json.loads((E/'artifact-readback.json').read_text());assert a['result']==b['result']=='verified'
# Evidence refs in the functional auditor are a point-in-time audit record;
# later report/publication files are tracked by this separate final index.
refs={}
for d in sorted(Path('evidence').glob('a2.1-*')):
 for p in sorted(d.rglob('*')):
  if p.is_file() and p.name not in {'verified-results.json','publication-verification.json','finalization.exit'}:refs[str(p)]=sha(p)
visual={str(p):sha(p) for d,a in [('a2.1-r4','arm64'),('a2.1-r6','amd64')] for p in sorted((Path('evidence')/d).glob(a+'-*.png')) if 'failure' not in p.name}
assert len(visual)==8
out={'status':'A2.1 diagnostic native session-owner backend verified','date':'2026-11-20','full_A2_complete':False,'alpha_beta_production_approved':False,'physical_ARM64':'pending','USB':'unchanged','installed_payload_growth_bytes':0,'results':a['results'],'visual_review':{'result':'eight final screenshots inspected','files':visual},'artifact_readback_sha256':sha(E/'artifact-readback.json'),'functional_audit_sha256':sha(E/'functional-audit.json'),'evidence_sha256':refs,'limits':['not enabled in ordinary desktop','initial login/process/grant/logout/relogin integration pending','fixed synthetic account only; production provisioning pending','SIGKILL does not run PAM cleanup','inherited startup input observation remains open']}
(E/'verified-results.json').write_text(json.dumps(out,indent=2)+'\n');print('A21_RESULTS_RECORDED')
