from pathlib import Path
import subprocess,os,sys,time,json,hashlib
arch=sys.argv[1];E=Path('evidence/m15.1-r6');D=Path(f'build/m151-r6-{arch}')
ready=E/f'{arch}-cases-ready.exit'
while not ready.exists():time.sleep(2)
assert ready.read_text().strip()=='0'
d=D/'bundles-badboot-as-v2';d.mkdir();subprocess.run(['cp','-c',str(D/'bundles/badboot.raucb'),str(d/'v2.raucb')],check=True);(d/'v2.raucb').chmod(0o444)
for tag,case in [('user','user'),('recovery','recovery'),('update','update'),('badboot','badboot'),('signature-rejected','update')]:
 env=dict(os.environ,M12_LOG_NAME=tag,M12_IMAGE_NAME=tag,M12_REUSE_IMAGE="1")
 if tag=='module-reload':env['M14_RELOAD']='1'
 if tag=='signature-rejected':
  d=D/'bundles-badsig';d.mkdir();p=d/'v2.raucb';subprocess.run(['cp','-c',str(D/'bundles/v2.raucb'),str(p)],check=True);p.chmod(0o600)
  with p.open('r+b') as f:
   f.seek(-8,2);n=int.from_bytes(f.read(8),'big');assert 128<n<1024*1024
   f.seek(-9,2);b=f.read(1);f.seek(-9,2);f.write(bytes([b[0]^1]))
  p.chmod(0o444);env['M12_REJECT_SIGNATURE']='1'
 with (E/f'{arch}-{tag}-runner.log').open('xb') as log:
  r=subprocess.run(['python3','scripts/test_m151_r6_boot.py',arch,case],env=env,stdout=log,stderr=log)
 (E/f'{arch}-{tag}-runtime.exit').write_text(str(r.returncode)+'\n')
 if r.returncode: (E/f'{arch}-runtime-r2.exit').write_text(str(r.returncode)+'\n')
 assert r.returncode==0,(arch,tag)
 print('M14_RUNTIME_CASE_PASS',arch,tag,flush=True)
(E/f'{arch}-runtime-r2.exit').write_text('0\n')
