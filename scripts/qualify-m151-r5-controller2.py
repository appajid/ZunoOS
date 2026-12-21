from pathlib import Path
import subprocess,time,json,hashlib
E=Path('evidence/m15.1-r5')
while not (E/'arm64-ready.exit').exists():time.sleep(3)
assert (E/'arm64-ready.exit').read_text().strip()=='0'
while not (E/'amd64-preflight-r8.exit').exists():time.sleep(3)
assert (E/'amd64-preflight-r8.exit').read_text().strip()=='0'
inputs={}
for pattern in ['scripts/qualify-m151-r5-controller2.py','scripts/run-m151-r5-qemu.py','scripts/test_m151_r5_boot.py','scripts/test_m151_normal_r5_controller2.py','tests/m1410/*','tests/m151/*','config/appearance/*','tests/m145/lifecycle-r2.sh','config/session-bus-policy/session-bus-r4.conf','config/session-lifecycle/*','config/session-isolation/*','updates-m142-r4/src/main.rs','hardware-native/*','controls/src/*.rs','controls/Cargo.toml','controls/Cargo.lock']:
 for p in Path('.').glob(pattern):
  if p.is_file():inputs[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest()
(E/'runtime-inputs.json').write_text(json.dumps(inputs,indent=2)+'\n')
# No build, audit or bulk hash reads run concurrently with these qualification VMs.
for a in ['arm64','amd64']:
 with (E/f'{a}-runtime-queue.log').open('x') as f:
  r=subprocess.run(['python3','scripts/test_m151_normal_r5_controller2.py',a],stdout=f,stderr=subprocess.STDOUT)
  if r.returncode==0:r=subprocess.run(['python3','scripts/run-m151-r5-qemu.py',a],stdout=f,stderr=subprocess.STDOUT)
  if r.returncode:(E/f'{a}-runtime.exit').write_text(str(r.returncode)+'\n')
 assert r.returncode==0,(a,r.returncode)
print('M142_ALL_RUNTIME_PASS',flush=True)
