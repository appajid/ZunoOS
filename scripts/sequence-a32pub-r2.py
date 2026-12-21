import subprocess,sys
arch=sys.argv[1];assert arch in ['arm64','amd64']
for m in ['fault','retry']:subprocess.run([sys.executable,'scripts/test-a32pub-r2.py',arch,m],check=True)
subprocess.run([sys.executable,'scripts/qualify-a32pub-desktop-r2.py',arch],check=True)
print('PUB_FULL_SEQUENCE_PASS',arch,flush=True)
