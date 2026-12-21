from pathlib import Path
import hashlib,json
E=Path('evidence/a2.3-r1')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())
r=read(E/'runtime-matrix.json');a=read(E/'artifact-verification.json');assert len(r['cases'])==6 and a['result'].startswith('verified')
assert read(E/'compiler-qcow-check.json')['exit_code']==0
out={'status':'verified bounded A2.3 lifecycle qualification','date':'2026-11-20','runtime_cases':r['cases'],'resources':r['resources'],'artifact_verification_sha256':sha(E/'artifact-verification.json'),'ordinary_cycles':read(E/'ordinary-cycle-counts.json'),'product_payload_changes':False,'added_root_bytes':0,'physical_ARM64':'pending','current_build_ThinkPad':'pending','USB':'unchanged','full_A2':'open; A2.4 provisioning remains','Alpha_Beta_approved':False,'next':'A2.4 user-created credentials/provisioning; remove shared fixture secrets from distributable images','document_sha256':{},'script_sha256':{},'evidence_sha256':{}}
for n in ['A2.3-results.txt','A2.3-provider-review.txt','A2.3-plan.txt','A2.3-reproduction.txt','A2-plan.txt','Release-Readiness-Checklist.txt']:
 p=Path('docs')/n;out['document_sha256'][str(p)]=sha(p)
for p in sorted(Path('scripts').glob('*a23*')):
 if p.is_file():out['script_sha256'][str(p)]=sha(p)
for p in sorted(E.rglob('*')):
 if p.is_file() and p.name not in ['verified-results.json','publication-verification.json','publication.log']:out['evidence_sha256'][str(p.relative_to(E))]=sha(p)
p=E/'verified-results.json';assert not p.exists();p.write_text(json.dumps(out,indent=2)+'\n');print('A23_ACCEPTED_BOUNDED_QUALIFICATION')
