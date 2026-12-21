from pathlib import Path
import subprocess,tempfile,shutil,json,hashlib,os,stat
E=Path('evidence/a3.2-abrollback-r2')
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
 d=Path('build/a32abrollback-r2-'+a);old=json.loads(Path('evidence/a3.2-ab-r1',a+'-payloads.json').read_text());qualification=json.loads((E/(a+'-updater-qualification.json')).read_text());assert qualification['result']=='verified' and sha(d/'zuno-update')==qualification['sha256'];records={}
 for version in ['v1','v2']:
  src=Path('build/a32ab-r1-'+a)/('root-'+version+'.squashfs');assert sha(src)==old['roots'][version]['sha256']
  with tempfile.TemporaryDirectory(prefix='abrollback-fixed-') as t:
   run(['mount','-t','tmpfs','-o','size=1800M','tmpfs',t]);tmp=Path(t)
   try:
    cached=tmp/'in.squashfs';shutil.copyfile(src,cached);root=tmp/'root';run(['unsquashfs','-no-progress','-d',str(root),str(cached)],stdout=subprocess.DEVNULL);cached.unlink();before=tree(root);old_binary_bytes=(root/'usr/lib/zunoos/zuno-update').stat().st_size
    run(['install','-m755',str(d/'zuno-update'),str(root/'usr/lib/zunoos/zuno-update')])
    if version=='v2':run(['install','-m755','tests/a32abrollback-r2/agent.sh',str(root/'usr/lib/zunoos/abqa-agent')])
    after=tree(root);diff={n for n in before.keys()|after.keys() if before.get(n)!=after.get(n)};allowed={'usr/lib/zunoos/zuno-update'}|({'usr/lib/zunoos/abqa-agent'} if version=='v2' else set());assert diff==allowed,diff
    run(['chroot',str(root),'/usr/bin/zuno-app-runtime','verify'],stdout=subprocess.DEVNULL)
    bundle=tmp/'bundle';bundle.mkdir();image=bundle/'rootfs.squashfs';run(['mksquashfs',str(root),str(image),'-comp','gzip','-Xcompression-level','1','-b','131072','-processors','2','-noappend','-no-progress'],stdout=subprocess.DEVNULL);target=d/('root-'+version+'.squashfs');shutil.copyfile(image,target);assert sha(target)==sha(image) and target.stat().st_size<512*1024**2;target.chmod(0o444)
    records[version]={'sha256':sha(target),'bytes':target.stat().st_size,'source_root_sha256':sha(src),'QA_growth_bytes':target.stat().st_size-src.stat().st_size,'diff_paths':sorted(diff),'updater_sha256':qualification['sha256'],'updater_bytes_growth':(d/'zuno-update').stat().st_size-old_binary_bytes}
    if version=='v2':
     (bundle/'manifest.raucm').write_text(f'[update]\ncompatible=zunoos-m9-{a}\nversion=ab-r1-v2\n[bundle]\nformat=verity\n[image.rootfs]\nfilename=rootfs.squashfs\n')
     keys=Path('build/m9-keys');output=d/'bundles/v2.raucb';run(['rauc','bundle','--cert='+str(keys/'trusted.cert.pem'),'--key='+str(keys/'trusted.key.pem'),str(bundle),str(output)],stdout=subprocess.DEVNULL)
     info=subprocess.check_output(['rauc','--keyring='+str(keys/'trusted.cert.pem'),'info',str(output)],text=True);assert sha(target) in info;(E/(a+'-v2-bundle-info.txt')).write_text(info);output.chmod(0o444);records[version]['bundle_sha256']=sha(output)
   finally:run(['umount',t])
 record={'result':'verified fixed updater and QA-only B observer source delta, development signature','roots':records,'QA_growth_bytes':records['v2']['QA_growth_bytes'],'default_shipping_root_growth_bytes':0,'new_default_services':0,'other_native_binaries_kernel_unchanged':True,'updater_is_explicit_native_exception':True,'v2':records['v2']};(E/(a+'-payloads.json')).write_text(json.dumps(record,indent=2)+'\n')
 p=d/'cut.img';target=d/'root-v1.squashfs';offset=194*1024**2
 with p.open('r+b') as f:
  f.seek(offset)
  with target.open('rb') as r:shutil.copyfileobj(r,f)
  f.flush();os.fsync(f.fileno())
 with p.open('rb') as f:
  f.seek(offset);left=target.stat().st_size;h=hashlib.sha256()
  while left:b=f.read(min(left,1048576));assert b;left-=len(b);h.update(b)
 assert h.hexdigest()==records['v1']['sha256']
 (E/(a+'-prepared.exit')).write_text('0\n');print('ABROLLBACK_PREPARED',a,flush=True)
