from pathlib import Path
import sys,subprocess,tempfile,stat,hashlib,json,shutil,os
arch=sys.argv[1];assert arch in ['arm64','amd64'];E=Path('evidence/a2.2-r8');D=Path(f'build/a22-r8-{arch}');B=Path(f'build/a22-native-r12-{arch}')
roles={n:'zuno-settings' for n in ['usr/lib/zunoos/zuno-shell','usr/lib/zunoos/zuno-picker','usr/lib/zunoos/settings/zuno-settings','usr/share/zuno/sample-bundle/zuno-settings']}
roles.update({'usr/lib/zunoos/compositor/desktop-shell.so':'desktop-shell.so','usr/lib/zunoos/zuno-controls':'zuno-controls','usr/bin/zuno-app-runtime':'zuno-app-runtime'})
new_files={'usr/lib/zunoos/zuno-session-owner':str(B/'session-owner'),'usr/lib/zunoos/zuno-session-resources':str(B/'session-resources'),'etc/pam.d/zuno-session':'config/session-owner/pam-session','etc/tmpfiles.d/zuno-login.conf':'config/session-owner/tmpfiles.conf','etc/systemd/system/zuno-login.socket':'config/session-owner/zuno-login.socket','etc/systemd/system/zuno-login@.service':'config/session-owner/zuno-login@.service','etc/systemd/system/zuno-session.service.d/login.conf':'config/session-owner/session.conf'}
for unit in ['zuno-first-app','zuno-app','zuno-picker','zuno-portal']:new_files[f'etc/systemd/system/{unit}.service.d/login.conf']='config/session-owner/admission.conf'
new_links={'etc/systemd/system/sockets.target.wants/zuno-login.socket':'../zuno-login.socket'}
manifests={'usr/lib/zunoos/settings/manifest','usr/share/zuno/sample-bundle/manifest'}
removed={'etc/systemd/system/multi-user.target.wants/zuno-portal.service'}
allowed_dirs={'etc/systemd/system/zuno-controls.service.d','etc/systemd/system/zuno-platform.service.d'}
for name in new_files|new_links:
 allowed_dirs.update(str(p) for p in Path(name).parents if str(p)!='.')
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def inspect(root):
 result={}
 for p in sorted(root.rglob('*')):
  s=p.lstat();row={'kind':stat.S_IFMT(s.st_mode),'mode':stat.S_IMODE(s.st_mode),'uid':s.st_uid,'gid':s.st_gid,'xattrs':{n:os.getxattr(p,n,follow_symlinks=False).hex() for n in os.listxattr(p,follow_symlinks=False)}}
  if stat.S_ISREG(s.st_mode):row.update(bytes=s.st_size,sha256=sha(p))
  elif stat.S_ISLNK(s.st_mode):row['target']=str(p.readlink())
  elif stat.S_ISCHR(s.st_mode) or stat.S_ISBLK(s.st_mode):row['device']=[__import__('os').major(s.st_rdev),__import__('os').minor(s.st_rdev)]
  result[str(p.relative_to(root))]=row
 return result
with tempfile.TemporaryDirectory(prefix='a22-root-audit-') as temp:
 subprocess.run(['mount','-t','tmpfs','-o','size=1700M','tmpfs',temp],check=True)
 try:
  root=Path(temp)/'root';old=Path(f'build/m152-r1-{arch}/root-v1.squashfs')
  cached=Path(temp)/'image.squashfs';shutil.copyfile(old,cached)
  subprocess.run(['unsquashfs','-no-progress','-d',str(root),str(cached)],check=True,stdout=subprocess.DEVNULL);cached.unlink()
  before=inspect(root);old_manifests={n:(root/n).read_bytes() for n in manifests};shutil.rmtree(root)
  shutil.copyfile(D/'root-v1.squashfs',cached)
  subprocess.run(['unsquashfs','-no-progress','-d',str(root),str(cached)],check=True,stdout=subprocess.DEVNULL);cached.unlink()
  units={}
  for p in (root/'etc/systemd/system').rglob('*'):
   if p.is_file() and any(x.startswith(('zuno-session','zuno-platform','zuno-update-health','zuno-first-app','zuno-app.')) for x in p.relative_to(root/'etc/systemd/system').parts):
    units[str(p.relative_to(root))]=p.read_text()
  (E/(arch+'-installed-unit-files.json')).write_text(json.dumps(units,indent=2)+'\n')
  with (E/(arch+'-final-unit-verify.txt')).open('w') as report:
   subprocess.run(['chroot',str(root),'systemd-analyze','verify','zuno-login.socket','zuno-login@.service','zuno-session.service','zuno-first-app.service','zuno-app.service','zuno-portal.service','zuno-platform.service'],stdout=report,stderr=report,check=True)
  after=inspect(root);added=after.keys()-before.keys();deleted=before.keys()-after.keys();assert deleted==removed,(deleted,removed)
  assert set(new_files)|set(new_links)<=added
  assert added-set(new_files)-set(new_links)<=allowed_dirs,added-set(new_files)-set(new_links)
  changed=set()
  for n in before.keys()&after.keys():
   if before[n]!=after[n]:changed.add(n)
  assert changed==set(roles)|manifests,(changed,set(roles)|manifests)
  for n in set(roles)|manifests:
   assert all(before[n][k]==after[n][k] for k in ['kind','mode','uid','gid']),n
  for n,binary in roles.items():assert sha(root/n)==sha(B/binary)
  for n,src in new_files.items():
   assert (root/n).read_bytes()==Path(src).read_bytes(),n
   assert after[n]['uid']==0 and after[n]['gid']==0 and after[n]['mode']==(0o755 if n.startswith('usr/') else 0o644),n
  for n,target in new_links.items():assert after[n]['target']==target and after[n]['uid']==0
  for n in added-set(new_files)-set(new_links):assert after[n]['kind']==stat.S_IFDIR and after[n]['mode']==0o755 and after[n]['uid']==0
  h=sha(B/'zuno-settings')
  for n in manifests:
   a=old_manifests[n].decode().splitlines();b=(root/n).read_text().splitlines();assert [v for v in a if not v.startswith('sha256=')]==[v for v in b if not v.startswith('sha256=')];assert 'sha256='+h in b
  for n in ['etc/systemd/system/zuno-controls.service.d/login.conf','etc/systemd/system/zuno-platform.service.d/login.conf']:assert not (root/n).exists()
  assert (root/'etc/systemd/system/multi-user.target.wants/zuno-platform.service').is_symlink()
  result={'result':'verified','arch':arch,'root_sha256':sha(D/'root-v1.squashfs'),'old_root_sha256':sha(old),'changed':sorted(changed),'added':sorted(added),'removed':sorted(deleted),'unchanged_entries':len(before)-len(changed)-len(deleted),'before':before,'after':after,'all_unlisted_content_and_metadata_identical':True}
  (E/(arch+'-root-audit.json')).write_text(json.dumps(result,indent=2)+'\n');print('A22_ROOT_AUDIT_PASS',arch,flush=True)
 finally:subprocess.run(['umount',temp],check=True)
