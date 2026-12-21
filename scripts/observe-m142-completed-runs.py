from pathlib import Path
import hashlib,json,time
E=Path('evidence/m14.2-r5')
for a in ['arm64','amd64']:
 p=E/f'{a}-runtime.exit'
 while not p.exists():time.sleep(5)
 assert p.read_text().strip()=='0'
q=json.loads(Path('evidence/m13-r7/driver-qualification.json').read_text());mods={}
for a in ['arm64','amd64']:
 p=Path(f'build/m13-gpu-r2-{a}/virtio-gpu.ko');h=hashlib.sha256(p.read_bytes()).hexdigest();assert q['architectures'][a]['CMS_cryptographic_signature_verified'] and h==q['architectures'][a]['signed_module_sha256'];mods[str(p)]={'sha256':h,'prior_CMS_qualification_unchanged':True}
l=json.loads(Path('evidence/m13-final/lpc-r3-driver-qualification.json').read_text());p=Path('build/m13-lpc-r3-amd64/lpc_ich.ko');h=hashlib.sha256(p.read_bytes()).hexdigest();assert l['CMS_cryptographic_signature_verified'] and h==l['module_sha256'];mods[str(p)]={'sha256':h,'prior_CMS_qualification_unchanged':True}
observed={}
for p in sorted(E.glob('*.serial.log')):
 s=p.read_text(errors='replace');io=[x.strip() for x in s.splitlines() if 'blocked in I/O wait' in x];retries=[x.strip() for x in s.splitlines() if 'ZUNO_M9 CONFIRM_RETRY' in x]
 if io or retries:observed[str(p)]={'blocked_IO_warnings':io,'confirmation_retries':retries}
(E/'post-runtime-observations.json').write_text(json.dumps({'result':'verified','modules':mods,'observations':observed,'scope':'Kernel I/O-wait warnings and transient confirmation retries are retained; successful bounded workflows do not qualify universal I/O latency, boot speed or physical hardware.','program_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()},indent=2)+'\n');print('M142_POST_RUNTIME_OBSERVATIONS_RECORDED')
