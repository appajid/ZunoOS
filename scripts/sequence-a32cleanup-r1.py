import subprocess,sys
arch=sys.argv[1];assert arch in ['arm64','amd64']
for m in ['unlinkfail','syncfail','retry']:subprocess.run([sys.executable,'scripts/test-a32cleanup-r1.py',arch,m],check=True)
subprocess.run([sys.executable,'scripts/qualify-a32cleanup-desktop-r1.py',arch],check=True)
print('CLEANUP_FULL_SEQUENCE_PASS',arch,flush=True)
