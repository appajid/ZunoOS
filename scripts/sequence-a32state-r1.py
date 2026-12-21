import subprocess,sys
arch=sys.argv[1];assert arch in ['arm64','amd64']
for mode in ['cut','retry']:subprocess.run([sys.executable,'scripts/test-a32state-r1.py',arch,mode],check=True)
subprocess.run([sys.executable,'scripts/qualify-a32state-desktop-r1.py',arch],check=True)
print('STATE_FULL_SEQUENCE_PASS',arch,flush=True)
