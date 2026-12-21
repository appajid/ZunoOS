from pathlib import Path
import sys,subprocess
a=sys.argv[1];assert a in ['arm64','amd64']
for mode in ['keyfail','headerfail','retry']:subprocess.run([sys.executable,'scripts/test-a32crypt-r1.py',a,mode],check=True)
subprocess.run([sys.executable,'scripts/qualify-a32crypt-desktop-r1.py',a],check=True)
print('CRYPT_FULL_SEQUENCE_PASS',a,flush=True)
