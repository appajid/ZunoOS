from pathlib import Path
import subprocess,hashlib,json,time
E=Path('evidence/m15.1-r6')
for a in ['arm64','amd64']:
 while not (E/f'{a}-cases-ready.exit').exists():time.sleep(3)
 assert (E/f'{a}-cases-ready.exit').read_text().strip()=='0'
 if a=='arm64':
  for c in ['normal-plain','normal-persistence','normal-flag']:
   assert (E/f'{a}-{c}-runtime.exit').read_text().strip()=='0'
   r=json.loads((E/f'{a}-{c}.json').read_text());assert r['serial_sha256']==hashlib.sha256((E/f'{a}-{c}.serial.log').read_bytes()).hexdigest()
 d=Path(f'build/m151-r6-{a}');target=d/'normal-gallery-supported.img';assert not target.exists()
 subprocess.run(['cp','-c',str(d/'installed.img'),str(target)],check=True);target.chmod(0o600)
 with (E/f'{a}-runtime-supported.log').open('x') as f:
  if a=='amd64':
   r=subprocess.run(['python3','scripts/test_m151_normal_r6_controller2.py',a],stdout=f,stderr=subprocess.STDOUT);assert r.returncode==0
  r=subprocess.run(['python3','scripts/test_m151_gallery_r6_supported.py',a],stdout=f,stderr=subprocess.STDOUT);assert r.returncode==0
  r=subprocess.run(['python3','scripts/run-m151-r6-qemu-supported.py',a],stdout=f,stderr=subprocess.STDOUT);assert r.returncode==0
print('M151_SUPPORTED_RUNTIME_PASS',flush=True)
