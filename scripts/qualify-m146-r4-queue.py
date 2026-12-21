from pathlib import Path
import subprocess,time,json,hashlib
E=Path('evidence/m14.6-r4')
while not (E/'arm64-ready.exit').exists():time.sleep(3)
assert (E/'arm64-ready.exit').read_text().strip()=='0'
inputs={}
for pattern in ['scripts/qualify-m146-r4-queue.py','scripts/run-m146-r4-qemu.py','scripts/test_m146_r4_boot.py','tests/m146/agent-r4.sh','tests/m146/notify-owner-r4.cpp','tests/m146/bus-policy-r4.sh','config/session-bus-policy/session-bus-r4.conf','tests/m143/session-isolation-r2.sh','tests/m144/session-isolation-r3.sh','tests/m143/runtime-probe-r3.rs','config/session-isolation/*','config/session-lifecycle/*','tests/m145/lifecycle-r2.sh','config/desktop/compositor-m144.conf','compositor/patch-teardown-m144-r3.py','updates-m142-r4/src/main.rs','updates-m142-r4/Cargo*','updates-m142-r4/.cargo/config.toml']:
 for p in Path('.').glob(pattern):
  if p.is_file():inputs[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest()
(E/'runtime-inputs.json').write_text(json.dumps(inputs,indent=2)+'\n')
# No build, audit or bulk hash reads run concurrently with these qualification VMs.
for a in ['arm64','amd64']:
 with (E/f'{a}-runtime-queue.log').open('x') as f:
  r=subprocess.run(['python3','scripts/run-m146-r4-qemu.py',a],stdout=f,stderr=subprocess.STDOUT)
 assert r.returncode==0,(a,r.returncode)
print('M142_ALL_RUNTIME_PASS',flush=True)
