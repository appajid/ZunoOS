from pathlib import Path
import tempfile,subprocess,shutil,os,json,hashlib
rows={}
for a in ['arm64','amd64']:
 sdk=Path('/var/tmp/zuno-compiler.m4-'+a);abi='aarch64-linux-gnu' if a=='arm64' else 'x86_64-linux-gnu';src='build/a32abrollback-r2-'+a+'/root-v1.squashfs'
 with tempfile.TemporaryDirectory() as td:
  root=Path(td)/'deps';args=['unsquashfs','-no-progress','-d',str(root),src]+['usr/lib/'+abi+'/'+name+'*' for name in ['libcryptsetup','libargon2','libdevmapper','libjson-c','libuuid','libblkid','libpopt','libudev','libselinux','libsepol','libpcre2','libgcrypt','libgpg-error','libkmod','libmount']]+['usr/sbin/veritysetup']
  subprocess.run(args,check=True,stdout=subprocess.DEVNULL);added={}
  for p in sorted(root.rglob('*')):
   if not p.is_file() and not p.is_symlink():continue
   dest=sdk/p.relative_to(root)
   if dest.exists():continue
   dest.parent.mkdir(parents=True,exist_ok=True)
   if p.is_symlink():
    if dest.is_symlink():continue
    dest.symlink_to(os.readlink(p));added[str(p.relative_to(root))]={'link':os.readlink(p)}
   else:shutil.copy2(p,dest);added[str(p.relative_to(root))]={'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
  subprocess.run(['chroot',str(sdk),'/usr/sbin/veritysetup','--version'],check=True)
  rows[a]={'source':'retained accepted root-v1.squashfs','SDK_only_missing_dependencies_added':added,'product_dependencies_changed':False}
Path('evidence/c1-r1/native-SDK-dependency-provenance.json').write_text(json.dumps(rows,indent=2)+'\n')
