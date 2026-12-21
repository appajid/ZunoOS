from pathlib import Path
import json,hashlib,stat
E=Path('evidence/a2.2-r10');core=json.loads((E/'core-verification.json').read_text());freeze=json.loads((E/'artifact-freeze.json').read_text());assert core['result']=='verified bounded core' and freeze['result']=='verified and read-only'
for p,h in core['source_sha256'].items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
for a in ['arm64','amd64']:
 for r in freeze['artifacts'][a].values():assert Path(r['path']).stat().st_size==r['bytes'] and stat.S_IMODE(Path(r['path']).stat().st_mode)==0o444
 for mode in ['normal','cold','diagnostic']:assert core['runtime']['cases'][a+'-'+mode]['result']=='verified'
for p in ['docs/A2.2-results.txt','docs/A2.2-session-contract.txt','docs/A2.2-reproduction.txt','docs/Release-Readiness-Checklist.txt']:assert Path(p).is_file()
assert json.loads((E/'visual-review.json').read_text())['result']=='reviewed'
# Pin preserved pilots as evidence, not as accepted runtime results.
hashes={}
for folder in sorted(Path('evidence').glob('a2.2*')):
 for p in sorted(folder.rglob('*')):
  if p.is_file() and p.name not in ['verified-results.json','publication-verification.json']:
   with p.open('rb') as f:hashes[str(p)]=hashlib.file_digest(f,'sha256').hexdigest()
docs={p:hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in ['docs/A2.2-results.txt','docs/A2.2-session-contract.txt','docs/A2.2-reproduction.txt','docs/Release-Readiness-Checklist.txt','docs/A2.2-plan.txt','docs/A2-plan.txt','README.md','AGENTS.md','docs/milestones.md']}
result={'status':'verified bounded A2.2 desktop integration','date':'2026-11-20','product_profiles':{a:str(Path('build/a22-r8-'+a).resolve()) for a in ['arm64','amd64']},'native_profiles':{a:str(Path('build/a22-native-r12-'+a).resolve()) for a in ['arm64','amd64']},'accepted_cases':core['runtime']['cases'],'resources':core['runtime']['resources'],'core_verification':'evidence/a2.2-r10/core-verification.json','artifact_freeze':'evidence/a2.2-r10/artifact-freeze.json','verified_native_only':True,'physical_ARM64':'pending','physical_ThinkPad_current_build':'pending','USB':'unchanged','full_A2':'open','production_release_approved':False,'Alpha_Beta_approved':False,'limits':['Fixed account/UID, synthetic credentials and development trust; user-created credentials remain A2.4','Managed native unit closure; no full same-UID/multiuser or logind provider qualification','Machine preference service can restart at the greeter; old PID/epoch refusal verified, not blanket session authorization of its API','SIGKILL cannot run PAM close; external third-party PAM resources remain outside guarantee','Read-only grant ownership scoped to managed processes; unmanaged retained FDs/copied data are not universally revocable','No new Wine/Windows/macOS/mobile/hardware/suspend/signed-update or boot-speed qualification','Earlier partial and unused cases retained; only explicit accepted-case mapping is verified'],'next':['A2.3 broader ordinary lifecycle/provider/regression qualification','A2.4 user-created credentials/provisioning','Continue A3..A6/B1..B2 release-readiness gates'],'evidence_sha256':hashes,'document_sha256':docs,'publication':'separate local publication-verification receipt; no public release approval'}
(E/'verified-results.json').write_text(json.dumps(result,indent=2)+'\n');print('A22_BOUNDED_MILESTONE_ACCEPTED')
