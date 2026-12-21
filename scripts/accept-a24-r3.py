from pathlib import Path
import json,hashlib
E=Path('evidence/a2.4-r3')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())
v=read(E/'artifact-verification.json');assert v['result'].startswith('verified') and not v['Alpha_Beta_approved'];assert read(E/'visual-review.json')['result']=='verified visual QA'
out={'status':'verified bounded A2.4 single-account provisioning','date':'2026-11-20','architectures':v['architectures'],'runtime_matrix_sha256':sha(E/'runtime-matrix.json'),'artifact_verification_sha256':sha(E/'artifact-verification.json'),'physical_ARM64':'pending','current_build_ThinkPad':'pending','USB':'unchanged','Alpha_Beta_approved':False,'full_accounts_session_release_gate':'open; reconcile current-candidate sleep/authorization and candidate-wide admission','product_root_growth_bytes':0,'native_qualification':'evidence/a2.4-r2 tool/source/terminal/root audits only; its disk profiles remain rejected','candidate_profiles':{a:str(Path('build/a24-r3-'+a).resolve()) for a in ['arm64','amd64']},'document_sha256':{},'script_sha256':{},'evidence_sha256':{}}
for n in ['A2.4-results.txt','A2.4-plan.txt','A2.4-provisioning-contract.txt','A2.4-reproduction.txt','A2-plan.txt','Release-Readiness-Checklist.txt']:
 p=Path('docs')/n;out['document_sha256'][str(p)]=sha(p)
for base in [Path('scripts'),Path('tests/a24'),Path('provisioning'),Path('installer')]:
 for p in sorted(base.rglob('*')):
  if p.is_file() and '__pycache__' not in p.parts and (base.name!='scripts' or 'a24' in p.name):out['script_sha256'][str(p)]=sha(p)
for directory in [Path('evidence/a2.4-r1'),Path('evidence/a2.4-r2'),E]:
 for p in sorted(directory.rglob('*')):
  if p.is_file() and p.name not in ['verified-results.json','publication-verification.json']:out['evidence_sha256'][str(p)]=sha(p)
p=E/'verified-results.json';assert not p.exists();p.write_text(json.dumps(out,indent=2)+'\n');print('A24_BOUNDED_PROVISIONING_ACCEPTED')
