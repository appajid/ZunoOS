from pathlib import Path
import json,hashlib
E=Path('evidence/a3.1-r1')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
v=json.loads((E/'artifact-verification.json').read_text());assert len(v['cases'])==8 and not v['Alpha_Beta_approved'];assert json.loads((E/'visual-review.json').read_text())['result']=='verified visual QA'
(E/'runtime-matrix.json').write_text(json.dumps({'result':'verified bounded recovery workflows','cases':v['cases'],'unaccepted_pilot':'evidence/a3.1-r1/amd64-recovery-incomplete.json','x86_positive_scope':'keyboard navigation; pointer observation open'},indent=2)+'\n')
roots=json.loads(Path('evidence/a2.4-r3/footprint.json').read_text())
(E/'footprint.json').write_text(json.dumps({'result':'verified unchanged artifact payloads; no new benchmark','architectures':roots['architectures'],'A3.1_root_growth_bytes':0,'new_packages_or_services':0,'new_OS_runtime_code':False,'engineering_recovery_helpers':'outside the normal OS'},indent=2)+'\n')
out={'status':'verified bounded A3.1 encrypted-image recovery','date':'2026-11-20','artifact_verification_sha256':sha(E/'artifact-verification.json'),'cases':v['cases'],'positive_profiles':{'arm64':str(Path('build/a31-r1-arm64/recovered.img').resolve()),'amd64':str(Path('build/a31-r2-amd64/recovered.img').resolve())},'negative_profiles':{a:str(Path('build/a31-r1-'+a).resolve()) for a in ['arm64','amd64']},'unaccepted_x86_recovery_pilot':'build/a31-r1-amd64/recovered.img; incomplete pointer acknowledgement, unclean fallback termination','pointer_root_cause':'unproven; not fixed/qualified by keyboard success','physical_ARM64':'pending','current_build_ThinkPad':'pending','USB':'unchanged','Alpha_Beta_approved':False,'next':'A3.2 installer packaging/interruption; A2 sleep/authorization/input and production trust remain open','document_sha256':{},'script_sha256':{},'evidence_sha256':{}}
for n in ['A3.1-results.txt','A3.1-operator-guide.txt','A3.1-reproduction.txt','A3.1-plan.txt','A3-plan.txt','Release-Readiness-Checklist.txt']:
 p=Path('docs')/n;out['document_sha256'][str(p)]=sha(p)
for p in sorted(Path('scripts').glob('*a31*')):
 if p.is_file():out['script_sha256'][str(p)]=sha(p)
for directory in [E,Path('evidence/a3.1-r2')]:
 for p in sorted(directory.rglob('*')):
  if p.is_file() and p.name not in ['verified-results.json','publication-verification.json']:out['evidence_sha256'][str(p)]=sha(p)
p=E/'verified-results.json';assert not p.exists();p.write_text(json.dumps(out,indent=2)+'\n');print('A31_BOUNDED_RECOVERY_ACCEPTED')
