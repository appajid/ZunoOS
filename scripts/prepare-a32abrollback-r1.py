from pathlib import Path
import subprocess,tempfile,shutil,json,hashlib,os,stat
E=Path('evidence/a3.2-abrollback-r1')
def run(args,**kw):return subprocess.run(args,check=True,**kw)
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def tree(root):
 rows={}
 for p in sorted(root.rglob('*')):
  s=p.lstat();n=str(p.relative_to(root))
  if stat.S_ISLNK(s.st_mode):rows[n]={'symlink':os.readlink(p),'uid':s.st_uid,'gid':s.st_gid}
  elif stat.S_ISREG(s.st_mode):rows[n]={'sha256':sha(p),'bytes':s.st_size,'mode':stat.S_IMODE(s.st_mode),'uid':s.st_uid,'gid':s.st_gid}
 return rows
for a in ['arm64','amd64']:
 d=Path('build/a32abrollback-r1-'+a);old=json.loads(Path('evidence/a3.2-ab-r1',a+'-payloads.json').read_text());src=Path('build/a32ab-r1-'+a)/'root-v2.squashfs';assert sha(src)==old['roots']['v2']['sha256'];assert sha(d/'root-v1.squashfs')==old['roots']['v1']['sha256']
 with tempfile.TemporaryDirectory(prefix='abrollback-root-') as t:
  run(['mount','-t','tmpfs','-o','size=1800M','tmpfs',t]);tmp=Path(t)
  try:
   cached=tmp/'in.squashfs';shutil.copyfile(src,cached);root=tmp/'root';run(['unsquashfs','-no-progress','-d',str(root),str(cached)],stdout=subprocess.DEVNULL);cached.unlink();before=tree(root)
   run(['install','-m755','tests/a32abrollback-r1/agent.sh',str(root/'usr/lib/zunoos/abqa-agent')]);after=tree(root);diff={n for n in before.keys()|after.keys() if before.get(n)!=after.get(n)};assert diff=={'usr/lib/zunoos/abqa-agent'},diff
   run(['chroot',str(root),'/usr/bin/zuno-app-runtime','verify'],stdout=subprocess.DEVNULL)
   bundle=tmp/'bundle';bundle.mkdir();image=bundle/'rootfs.squashfs';run(['mksquashfs',str(root),str(image),'-comp','gzip','-Xcompression-level','1','-b','131072','-processors','2','-noappend','-no-progress'],stdout=subprocess.DEVNULL);target=d/'root-v2.squashfs';shutil.copyfile(image,target);assert sha(target)==sha(image) and target.stat().st_size<512*1024**2;target.chmod(0o444)
   (bundle/'manifest.raucm').write_text(f'[update]\ncompatible=zunoos-m9-{a}\nversion=ab-r1-v2\n[bundle]\nformat=verity\n[image.rootfs]\nfilename=rootfs.squashfs\n')
   keys=Path('build/m9-keys');output=d/'bundles/v2.raucb';run(['rauc','bundle','--cert='+str(keys/'trusted.cert.pem'),'--key='+str(keys/'trusted.key.pem'),str(bundle),str(output)],stdout=subprocess.DEVNULL)
   info=subprocess.check_output(['rauc','--keyring='+str(keys/'trusted.cert.pem'),'info',str(output)],text=True);assert sha(target) in info;(E/(a+'-v2-bundle-info.txt')).write_text(info);output.chmod(0o444)
   v2={'sha256':sha(target),'bytes':target.stat().st_size,'bundle_sha256':sha(output),'updater_sha256':old['roots']['v2']['updater_sha256']}
   record={'result':'verified QA-only B observer source delta and development signature','source_B_root_sha256':sha(src),'A_root_sha256':sha(d/'root-v1.squashfs'),'QA_root_sha256':sha(target),'QA_root_bytes':target.stat().st_size,'QA_growth_bytes':target.stat().st_size-src.stat().st_size,'default_growth_bytes':0,'new_default_services':0,'QA_observer_services':1,'diff_paths':sorted(diff),'existing_native_binaries_unchanged':True,'A_unchanged':True,'v2':v2};(E/(a+'-payloads.json')).write_text(json.dumps(record,indent=2)+'\n')
  finally:run(['umount',t])
 (E/(a+'-prepared.exit')).write_text('0\n');print('ABROLLBACK_PREPARED',a,flush=True)
