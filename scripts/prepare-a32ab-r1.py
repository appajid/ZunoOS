from pathlib import Path
import subprocess,tempfile,shutil,json,hashlib,os,stat
E=Path('evidence/a3.2-ab-r1')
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
 d=Path('build/a32ab-r1-'+a);src=Path('build/a22-r8-'+a)/'root-v1.squashfs';expected=json.loads(Path('evidence/a2.2-r8',a+'-assembly.json').read_text());assert sha(src)==expected['root_sha256'];records={}
 with tempfile.TemporaryDirectory(prefix='ab-root-') as t:
  run(['mount','-t','tmpfs','-o','size=1800M','tmpfs',t]);tmp=Path(t)
  try:
   cached=tmp/'input.squashfs';shutil.copyfile(src,cached);root=tmp/'root';run(['unsquashfs','-no-progress','-d',str(root),str(cached)],stdout=subprocess.DEVNULL);cached.unlink();before=tree(root)
   updater=sha(root/'usr/lib/zunoos/zuno-update');(E/(a+'-rauc-system.conf')).write_bytes((root/'etc/rauc/system.conf').read_bytes())
   (E/(a+'-updater-health.service')).write_bytes((root/'etc/systemd/system/zuno-update-health.service').read_bytes())
   run(['install','-m755','tests/a32ab-r1/agent.sh',str(root/'usr/lib/zunoos/abqa-agent')]);run(['install','-m644','tests/a32ab-r1/zuno-abqa.service',str(root/'etc/systemd/system/zuno-abqa.service')]);(root/'etc/systemd/system/multi-user.target.wants/zuno-abqa.service').symlink_to('../zuno-abqa.service')
   manifest=root/'usr/lib/zunoos/settings/manifest';original_manifest=manifest.read_bytes();qa={'usr/lib/zunoos/abqa-agent','etc/systemd/system/zuno-abqa.service','etc/systemd/system/multi-user.target.wants/zuno-abqa.service'}
   for version in ['v1','v2','badhealth']:
    (root/'usr/lib/zunoos/system-version').write_text('v1\n' if version=='v1' else 'ab-r1-'+version+'\n');manifest.write_bytes(original_manifest)
    if version=='badhealth':
     text=manifest.read_text();assert '\nsha256=' in '\n'+text;manifest.write_text('\n'.join('sha256='+'0'*64 if l.startswith('sha256=') else l for l in text.splitlines())+'\n')
    after=tree(root);diff={n for n in before.keys()|after.keys() if before.get(n)!=after.get(n)};allow=qa|({'usr/lib/zunoos/system-version'} if version!='v1' else set())|({'usr/lib/zunoos/settings/manifest'} if version=='badhealth' else set());assert diff==allow,(a,version,diff-allow,allow-diff)
    assert sha(root/'usr/lib/zunoos/zuno-update')==updater
    check=subprocess.run(['chroot',str(root),'/usr/bin/zuno-app-runtime','verify'],capture_output=True,text=True);assert (check.returncode!=0)==(version=='badhealth');(E/(a+'-'+version+'-builtin-verify.txt')).write_text(check.stdout+check.stderr)
    image=tmp/'root.squashfs';run(['mksquashfs',str(root),str(image),'-comp','gzip','-Xcompression-level','1','-b','131072','-processors','2','-noappend','-no-progress'],stdout=subprocess.DEVNULL)
    assert image.stat().st_size<512*1024**2
    out=d/('root-'+version+'.squashfs');shutil.copyfile(image,out);assert sha(out)==sha(image);out.chmod(0o444)
    records[version]={'sha256':sha(out),'bytes':out.stat().st_size,'diff_paths':sorted(diff),'native_binaries_unchanged':True,'updater_sha256':updater,'builtin_verify_exit':check.returncode}
    if version!='v1':
     bundle=tmp/'bundle';bundle.mkdir();(image).rename(bundle/'rootfs.squashfs');(bundle/'manifest.raucm').write_text(f'[update]\ncompatible=zunoos-m9-{a}\nversion=ab-r1-{version}\n[bundle]\nformat=verity\n[image.rootfs]\nfilename=rootfs.squashfs\n')
     keys=Path('build/m9-keys');output=d/'bundles'/(version+'.raucb');run(['rauc','bundle','--cert='+str(keys/'trusted.cert.pem'),'--key='+str(keys/'trusted.key.pem'),str(bundle),str(output)],stdout=subprocess.DEVNULL)
     info=subprocess.check_output(['rauc','--keyring='+str(keys/'trusted.cert.pem'),'info',str(output)],text=True);assert records[version]['sha256'] in info;(E/(a+'-'+version+'-bundle-info.txt')).write_text(info);records[version]['bundle_sha256']=sha(output);assert output.stat().st_size<512*1024**2;output.chmod(0o444);shutil.rmtree(bundle)
    else:image.unlink()
   (E/(a+'-payloads.json')).write_text(json.dumps({'result':'verified source/package delta and development signature','source_root_sha256':expected['root_sha256'],'roots':records,'shipping_root_modified':False,'default_shipping_growth_bytes':0,'QA_v1_growth_bytes':records['v1']['bytes']-expected['root_bytes'],'new_default_resident_services':0,'QA_observer_service':1},indent=2)+'\n')
  finally:run(['umount',t])
 for case in ['control','update','badhealth']:
  p=d/(case+'.img');root=d/'root-v1.squashfs'
  with p.open('r+b') as f:
   f.seek(expected['root_offset'])
   with root.open('rb') as r:shutil.copyfileobj(r,f)
   f.flush();os.fsync(f.fileno())
  with p.open('rb') as f:
   f.seek(expected['root_offset']);left=root.stat().st_size;h=hashlib.sha256()
   while left:b=f.read(min(left,1048576));assert b;left-=len(b);h.update(b)
  assert h.hexdigest()==records['v1']['sha256']
 (E/(a+'-prepared.exit')).write_text('0\n');print('AB_PREPARED',a,flush=True)
