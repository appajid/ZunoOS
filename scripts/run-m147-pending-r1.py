from pathlib import Path
import subprocess,os,time,json,hashlib
E=Path('evidence/m14.7-pending-r1');main=Path('evidence/m14.7-r5')
while not (main/'all-audits.exit').exists():
 p=main/'compiler-audits.exit'
 if p.exists():assert p.read_text().strip()=='0','core audits failed'
 time.sleep(3)
assert (main/'all-audits.exit').read_text().strip()=='0'
base=json.loads((main/'arm64-recovery-state-audit.json').read_text());assert base['result']=='verified' and 'm12-user-note.txt' not in base['user_tree']
inputs=json.loads((E/'runtime-inputs.json').read_text())
for p,h in inputs.items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
env=dict(os.environ,M12_LOG_NAME='signature-pending',M12_IMAGE_NAME='signature-pending',M12_REJECT_SIGNATURE='1');env.pop('M12_REUSE_IMAGE',None)
with (E/'runner.log').open('xb') as f:r=subprocess.run(['python3','scripts/test_m147_pending_r1_boot.py','arm64','update'],env=env,stdout=f,stderr=subprocess.STDOUT)
(E/'runtime.exit').write_text(str(r.returncode)+'\n');assert r.returncode==0
r=json.loads((E/'arm64-signature-pending.json').read_text());assert r['result']=='verified'
assert 'pending caller final signature refusal obtained through explicit stage-status' in r['checks']
assert any(x.startswith('controlled worker stop request') for x in r['checks'])
while not (E/'audits.exit').exists():time.sleep(3)
assert (E/'audits.exit').read_text().strip()=='0'
for p,h in inputs.items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
refs={}
for n in ['runtime-inputs.json','arm64-signature-pending.json','arm64-signature-pending-state-audit.json','arm64-signature-pending-gpt-audit.json','arm64-signature-pending-slots-audit.json','arm64-signature-pending-grub.cfg','runtime.exit','audits.exit']:
 p=E/n;refs[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest()
(main/'pending-signature-followup.json').write_text(json.dumps({'result':'verified','architecture':'arm64','scope':'Controlled worker stop request across original 180-second caller window; resume, explicit final failed status, actual signature refusal, no B boot, native shutdown; independent stopped disk/state/GPT/slots/diagnostic GRUB checks. Extra diagnostic observer tools only; no product root/initrd change.','base':'fresh copy of clean audited recovery case with baseline user tree and no prior update receipt','files_sha256':refs,'input_sha256':inputs},indent=2)+'\n');print('M147_PENDING_SIGNATURE_FOLLOWUP_VERIFIED',flush=True)
