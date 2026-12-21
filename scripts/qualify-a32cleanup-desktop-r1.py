from pathlib import Path
import sys,json,time,subprocess
arch=sys.argv[1];assert arch in ['arm64','amd64'];E=Path('evidence/a3.2-cleanup-r1');receipt=E/(arch+'-retry-runtime.json');end=time.monotonic()+2400
while True:
 try:
  if json.loads(receipt.read_text())['result']=='verified':break
 except (OSError,ValueError):pass
 assert time.monotonic()<end;time.sleep(1)
d=Path('build/a32cleanup-r1-'+arch);assert not (d/'normal.img').exists();(d/'installed.img').chmod(0o444);subprocess.run(['cp','-c',str(d/'installed.img'),str(d/'normal.img')],check=True);(d/'normal.img').chmod(0o600)
for mode in ['normal','cold']:subprocess.run([sys.executable,'scripts/run-a32cleanup-desktop-r1.py',arch,mode],check=True)
print('SPACE_DESKTOP_SEQUENCE_PASS',arch,flush=True)
