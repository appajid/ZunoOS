from pathlib import Path
import os,subprocess,time,json,hashlib
E=Path('evidence/m15.1-r6');D=Path('build/m151-r6-amd64')
while not (E/'amd64-ack3-cases-ready.exit').exists():time.sleep(2)
assert (E/'amd64-ack3-cases-ready.exit').read_text().strip()=='0'
for c,mode in [('badboot','badboot'),('signature-rejected','update')]:
 tag=c+('-r3' if c=='badboot' else '-r2');env=dict(os.environ,M12_LOG_NAME=tag,M12_IMAGE_NAME=tag,M12_REUSE_IMAGE='1')
 if c=='signature-rejected':env['M12_REJECT_SIGNATURE']='1'
 with (E/f'amd64-{tag}-runner.log').open('xb') as f:r=subprocess.run(['python3','scripts/test_m151_r6_boot_ack3.py','amd64',mode],env=env,stdout=f,stderr=f)
 (E/f'amd64-{tag}-runtime.exit').write_text(str(r.returncode)+'\n');assert r.returncode==0,tag
 print('M151_POINTER_RUNTIME_PASS',tag,flush=True)
# Bind retained successes, not their failed aggregate status.
for a,cs in [('arm64',['normal-plain','normal-persistence','normal-flag','normal-gallery-supported','user','recovery','update','badboot','signature-rejected']),('amd64',['normal-plain','normal-persistence','normal-flag','normal-gallery-supported','user','recovery','update-r2','badboot-r3','signature-rejected-r2'])]:
 for c in cs:
  assert (E/f'{a}-{c}-runtime.exit').read_text().strip()=='0'
  r=json.loads((E/f'{a}-{c}.json').read_text());assert r['serial_sha256']==hashlib.sha256((E/f'{a}-{c}.serial.log').read_bytes()).hexdigest()
 (E/f'{a}-runtime-r3.exit').write_text('0\n')
print('M151_ALL18_RUNTIME_PASS',flush=True)
