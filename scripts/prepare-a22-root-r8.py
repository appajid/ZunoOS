from pathlib import Path
import subprocess,tempfile,shutil,json,hashlib
E=Path('evidence/a2.2-r8')
for a in ['arm64','amd64']:
 D=Path('build/a22-r8-'+a);assert not (D/'root-v1.squashfs').exists();before=Path('build/a22-r7-'+a+'/root-v1.squashfs');record=json.loads(Path('evidence/a2.2-r7',a+'-assembly.json').read_text())
 with tempfile.TemporaryDirectory(prefix='a22-repack-') as t:
  subprocess.run(['mount','-t','tmpfs','-o','size=1700M','tmpfs',t],check=True)
  try:
   temp=Path(t);cached=temp/'input.squashfs';shutil.copyfile(before,cached)
   with cached.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==record['root_sha256']
   root=temp/'root';subprocess.run(['unsquashfs','-no-progress','-d',str(root),str(cached)],check=True,stdout=subprocess.DEVNULL);cached.unlink()
   subprocess.run(['install','-m755',f'build/a22-native-r12-{a}/desktop-shell.so',str(root/'usr/lib/zunoos/compositor/desktop-shell.so')],check=True)
   subprocess.run(['install','-m644','config/session-owner/zuno-login@.service',str(root/'etc/systemd/system/zuno-login@.service')],check=True)
   subprocess.run(['chroot',str(root),'/usr/bin/zuno-app-runtime','verify'],check=True)
   image=temp/'root.squashfs';subprocess.run(['mksquashfs',str(root),str(image),'-comp','gzip','-Xcompression-level','1','-b','131072','-processors','2','-noappend','-no-progress'],check=True)
   shutil.copyfile(image,D/'root-v1.squashfs')
   with image.open('rb') as f:expected=hashlib.file_digest(f,'sha256').hexdigest()
   with (D/'root-v1.squashfs').open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==expected
   (E/(a+'-ram-repack.json')).write_text(json.dumps({'result':'verified','input':str(before),'input_sha256':record['root_sha256'],'output_sha256':expected,'replaced':'usr/lib/zunoos/compositor/desktop-shell.so','temporary_storage':'compiler guest RAM tmpfs; persistent result Macintosh HD2'},indent=2)+'\n')
  finally:subprocess.run(['umount',t],check=True)
 subprocess.run(['python3','scripts/record_m9_payload.py',str(D),'v1'],check=True)
 (E/(a+'-payload-ready.exit')).write_text('0\n');print('A22_RAM_ROOT_READY',a,flush=True)
