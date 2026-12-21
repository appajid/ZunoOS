from pathlib import Path
import subprocess,time,json,sys
E=Path('evidence/c1-r1');end=time.monotonic()+18000
for n in ['compiler-final-clean.json','image-identity.json']:
 while not (E/n).exists():assert time.monotonic()<end;time.sleep(2)
# Do not check a writable QCOW image while its QEMU still owns it.
cfg=json.loads(Path('config/storage.local.json').read_text())
while True:
 ps=subprocess.check_output(['ps','-axo','command'],text=True)
 running=[l for l in ps.splitlines() if l.lstrip().startswith('qemu-system-') and 'nova-builder-overlay2.qcow2' in l]
 if not running:break
 assert time.monotonic()<end;time.sleep(2)
p=Path(cfg['workspace'])/'.zuno-active-vm/nova-builder-overlay2.qcow2';assert p.is_file()
r=subprocess.run(['qemu-img','check',str(p)],capture_output=True,text=True);(E/'compiler-container-check.txt').write_text(r.stdout+r.stderr);assert r.returncode==0 and 'No errors were found on the image.' in r.stdout
subprocess.run([sys.executable,'scripts/identity-c1-r1.py'],check=True)
print('C1_STOPPED_COMPILER_AND_IDENTITY_PASS',flush=True)
