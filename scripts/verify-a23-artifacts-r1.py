from pathlib import Path
import hashlib,json,stat,subprocess
E=Path('evidence/a2.3-r1');old=Path('evidence/a2.2-r10')
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_text())
def gpt(p):
 v=read(p)['partitiontable'];v.pop('device',None)
 for row in v['partitions']:row.pop('node',None)
 return v
sources=read(E/'product-source-before.json')
for p,h in sources.items():assert sha(Path(p))==h,p
assert read(E/'shipping-source-identity.json')['result']=='verified'
cases={}
for a in ['arm64','amd64']:
 base=read(E/(a+'-installed-state-audit.json'));prior=read(old/(a+'-installed-state-audit.json'));assert base==dict(prior,auditor='scripts/audit-a23-state-r1.py'),a
 for case in ['installed','normal','diagnostic']:
  assert (E/(a+'-'+case+'-disk-audit.exit')).read_text().strip()=='0'
  assert gpt(E/(a+'-'+case+'-gpt.json'))==gpt(old/(a+'-installed-gpt.json'))
  assert read(E/(a+'-'+case+'-luks-metadata.json'))==read(old/(a+'-installed-luks-metadata.json'))
  env=dict(l.split('=',1) for l in (E/(a+'-'+case+'-grubenv.txt')).read_text().splitlines() if '=' in l)
  assert env['ORDER']=='A B' and env['A_OK']=='1' and env['A_TRY']=='0',env
  if case!='installed':
   p=Path('build/a23-r1-'+a)/(case+'.img');assert stat.S_IMODE(p.stat().st_mode)==0o444
   rb=read(E/(a+'-'+case+'-root-readback.json'));assert rb['result']=='verified'
   cases[a+'-'+case]={'path':str(p.resolve()),'bytes':p.stat().st_size,'mode':'0444','root_A':rb,'state_audit_sha256':sha(E/(a+'-'+case+'-state-audit.json')),'scope':'Root A payload SHA plus read-only decrypted state/GPT/LUKS/boot-state audits; not a full raw image checksum'}
 for name in ['session-owner','session-resources']:
  assert Path('build/a22-native-r12-'+a,name).stat().st_size<=65536
 p=Path('build/a22-r8-'+a+'/installed.img');assert stat.S_IMODE(p.stat().st_mode)==0o444
 tools=Path('build/a23-r1-'+a+'/tools-v10')
 for line in (tools/'SHA256SUMS').read_text().splitlines():
  h,n=line.split();assert sha(tools/n)==h
assert read(E/'compiler-cleanup.json')['loops_detached'] and read(E/'compiler-shutdown.json')['root_readonly']
out={'result':'verified bounded artifact and stopped-state audits','cases':cases,'shipping_source_sha256':sources,'prior_acceptance_sha256':sha(old/'verified-results.json'),'product_payload_changes':False,'added_root_bytes':0,'packages_or_daemons_added':0,'physical_ARM64':'pending','USB':'unchanged','Alpha_Beta_approved':False}
(E/'artifact-verification.json').write_text(json.dumps(out,indent=2)+'\n');print('A23_ARTIFACT_STATE_GATES_PASS')
