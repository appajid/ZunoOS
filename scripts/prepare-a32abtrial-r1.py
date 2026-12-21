from pathlib import Path
import subprocess,json,hashlib,stat
E=Path('evidence/a3.2-abtrial-r1')
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
for a in ['arm64','amd64']:
 source=Path('build/a32abrollback-r2-'+a);d=Path('build/a32abtrial-r1-'+a);d.mkdir();(d/'bundles').mkdir();prior=Path('evidence/a3.2-abrollback-r2');artifact=json.loads((prior/(a+'-artifact-verification.json')).read_text());payload=json.loads((prior/(a+'-payloads.json')).read_text())
 for rel,h in [('cut.img',artifact['images']['resume']['sha256']),('root-v1.squashfs',payload['roots']['v1']['sha256']),('root-v2.squashfs',payload['roots']['v2']['sha256']),('bundles/v2.raucb',payload['v2']['bundle_sha256'])]:
  src=source/('resume.img' if rel=='cut.img' else rel);p=d/rel;assert not p.exists();subprocess.run(['cp','-c',str(src),str(p)],check=True);p.chmod(0o600 if rel=='cut.img' else 0o444);assert p.stat().st_nlink==1 and sha(p)==h
  print('EXACT_ACCEPTED_COPY',a,rel,flush=True)
 payload.update({'reused_without_modification':True,'additional_growth_bytes':0,'native_tests_inherited_not_rerun':True});(E/(a+'-payloads.json')).write_text(json.dumps(payload,indent=2)+'\n');(E/(a+'-updater-qualification.json')).write_bytes((prior/(a+'-updater-qualification.json')).read_bytes())
 (E/(a+'-input-identity.json')).write_text(json.dumps({'result':'verified exact accepted input copy','source':str((source/'resume.img').resolve()),'source_accepted_sha256':artifact['images']['resume']['sha256'],'clone_preboot_sha256':sha(d/'cut.img'),'roots_bundle_exact_reuse':True,'source_receipt':str(prior/'verified-results.json')},indent=2)+'\n')
 (E/(a+'-prepared.exit')).write_text('0\n');print('ABTRIAL_PREPARED',a,flush=True)
