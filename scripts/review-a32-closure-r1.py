from pathlib import Path
import json,hashlib,importlib.util,subprocess
E=Path('evidence/a3.2-closure-r1');R=Path.cwd()
assert not (E/'verified-results.json').exists(),'Preserve accepted review; use fresh output names'
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
pairs=[('a3.1-r1','A3.1'),('a3.2-r2','A3.2'),('a3.2-space-r1','A3.2-space'),('a3.2-copy-r1','A3.2-copy'),('a3.2-crypt-r1','A3.2-crypt'),('a3.2-statecut-r1','A3.2-statecut'),('a3.2-publish-r2','A3.2-publish'),('a3.2-cleanup-r1','A3.2-cleanup'),('a3.2-ab-r1','A3.2-ab'),('a3.2-abcut-r1','A3.2-abcut'),('a3.2-abready-r1','A3.2-abready'),('a3.2-abrollback-r2','A3.2-abrollback'),('a3.2-abtrial-r1','A3.2-abtrial')]
ledger=[]
for folder,release in pairs:
 p=Path('evidence')/folder/'verified-results.json';q=Path('/Volumes/Macintosh HD2/ZunoOS/releases')/release/'verified-results.json';r=json.loads(p.read_text());assert r['status'].startswith('verified bounded');assert sha(p)==sha(q)
 pub=q.parent/'publication-verification.json';pr=json.loads(pub.read_text());record=pr.get('files',{}).get('verified-results.json')
 if record:assert record['sha256']==sha(p)
 if 'accepted_results_sha256' in pr:assert pr['accepted_results_sha256']==sha(p)
 ledger.append({'checkpoint':folder,'status':r['status'],'canonical':str(p),'canonical_sha256':sha(p),'published_copy':str(q),'published_copy_matches':True,'publication_receipt_sha256':sha(pub),'scope':'bounded historical evidence; not whole-candidate release proof'})
(E/'evidence-ledger.json').write_text(json.dumps({'result':'verified evidence/report identity reconciliation','checkpoints':ledger,'count':len(ledger),'raw_images_or_archives_rehashed':False,'runtime_tests_rerun':False},indent=2)+'\n')
spec=importlib.util.spec_from_file_location('readiness',R/'scripts/release_readiness.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
statuses={g:('bounded' if g in {'baseline','accounts-session','install-recovery','desktop-accessibility','resources-reliability','operator-guidance'} else 'pending') for g in m.CORE|{'physical-amd64','physical-arm64','alpha-feedback'}}
results={};cid='zunoos-a32-abtrial-r1-engineering-only'
for track in ['qemu-alpha','x86-beta','dual-beta']:
 data={'schema':1,'candidate_id':cid,'track':track,'architectures':sorted(m.TRACKS[track]),'gates':[{'id':g,'status':statuses[g]} for g in sorted(statuses)]};p=E/(track+'-checklist.json');p.write_text(json.dumps(data,indent=2)+'\n');r=m.evaluate(data,E,track,cid);assert r['admission']=='blocked' and not r['production_approval'] and {g['gate'] for g in r['blockers']}==m.required(track)
 proc=subprocess.run(['python3','scripts/release_readiness.py',str(p),'--track',track,'--candidate',cid],capture_output=True,text=True);assert proc.returncode==2 and json.loads(proc.stdout)==r
 if track=='x86-beta':assert 'physical-arm64' not in {x['gate'] for x in r['blockers']}
 if track=='dual-beta':assert 'physical-arm64' in {x['gate'] for x in r['blockers']}
 (E/(track+'-admission.json')).write_text(json.dumps(r,indent=2)+'\n');results[track]={'admission':'blocked','required_gate_count':len(m.required(track)),'exit_code':proc.returncode}
(E/'admission-review.json').write_text(json.dumps({'result':'verified fail-closed current engineering dossier','tracks':results,'meaning':'bounded and pending evidence is not passed; this is a review dossier, not an integrated release candidate'},indent=2)+'\n')
inputs=['docs/Release-Readiness-Checklist.txt','docs/A3-plan.txt','docs/A3.2-remaining-matrix.txt','docs/Beta-Readiness-Status-2026-11-22.txt','provisioning/README.txt','scripts/package-a32-r2.py','scripts/verify-a32-package.py','config/updates/grub.cfg','config/installer/initramfs-bottom','scripts/release_readiness.py','evidence/a3.1-r1/recovery-tool-environment.json','evidence/a3.2-space-r1/package-verification.json','evidence/a2.4-r3/template-pins.json']
(E/'review-inputs.json').write_text(json.dumps({'result':'pinned source and documentation review','inputs':{n:sha(Path(n)) for n in inputs},'finding_boundaries':{'installer':'README requires curated Linux dependencies, fresh regular-file destination; not physical installer','package':'local inventory and older pinned template, not integrated corrected signed release','recovery':'qualified compiler environment is ARM64 Linux, not standalone per-ABI rescue media','boot_state':'GRUB env selects OK/untried slots and halts if no choice; corruption/during-write behavior not runtime-qualified by source inspection'}},indent=2)+'\n')
print('A32_CLOSURE_RECONCILIATION_PASS',len(ledger),'checkpoints;',results)
