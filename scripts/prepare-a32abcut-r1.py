from pathlib import Path
import subprocess,tempfile,shutil,json,hashlib,os,stat
E=Path('evidence/a3.2-abcut-r1')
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
 d=Path('build/a32abcut-r1-'+a);sdk=Path('/var/tmp/zuno-compiler.m4-'+a);out=sdk/'out-a32abcut-r1';out.mkdir()
 for name,dest,flags in [('write-gate.cpp','write-gate.so',['-shared','-fPIC','-pthread','-ldl']),('probe.cpp','probe',[])]:
  (sdk/'tmp'/name).write_bytes((Path('tests/a32abcut-r1')/name).read_bytes());run(['chroot',str(sdk),'c++','-std=c++20','-Os','-Wall','-Wextra','-Werror','/tmp/'+name,'-o','/out-a32abcut-r1/'+dest]+flags)
 src=Path('build/a32ab-r1-'+a)/'root-v1.squashfs';old=json.loads(Path('evidence/a3.2-ab-r1',a+'-payloads.json').read_text());assert sha(src)==old['roots']['v1']['sha256'];assert sha(d/'bundles/v2.raucb')==old['roots']['v2']['bundle_sha256']
 with tempfile.TemporaryDirectory(prefix='abcut-root-') as t:
  run(['mount','-t','tmpfs','-o','size=1800M','tmpfs',t]);tmp=Path(t)
  try:
   cached=tmp/'in.squashfs';shutil.copyfile(src,cached);root=tmp/'root';run(['unsquashfs','-no-progress','-d',str(root),str(cached)],stdout=subprocess.DEVNULL);cached.unlink();before=tree(root)
   run(['install','-m755','tests/a32abcut-r1/agent.sh',str(root/'usr/lib/zunoos/abqa-agent')]);run(['install','-m755',str(out/'write-gate.so'),str(root/'usr/lib/zunoos/abcut-write-gate.so')]);(root/'etc/systemd/system/rauc.service.d').mkdir(exist_ok=True);run(['install','-m644','tests/a32abcut-r1/rauc-qa.conf',str(root/'etc/systemd/system/rauc.service.d/abcut-qa.conf')])
   after=tree(root);diff={n for n in before.keys()|after.keys() if before.get(n)!=after.get(n)};assert diff=={'usr/lib/zunoos/abqa-agent','usr/lib/zunoos/abcut-write-gate.so','etc/systemd/system/rauc.service.d/abcut-qa.conf'},diff
   run(['chroot',str(root),'/usr/bin/zuno-app-runtime','verify'],stdout=subprocess.DEVNULL)
   image=tmp/'root.squashfs';run(['mksquashfs',str(root),str(image),'-comp','gzip','-Xcompression-level','1','-b','131072','-processors','2','-noappend','-no-progress'],stdout=subprocess.DEVNULL);target=d/'root-v1.squashfs';shutil.copyfile(image,target);assert sha(target)==sha(image) and target.stat().st_size<512*1024**2;target.chmod(0o444)
   record={'result':'verified QA-only source delta','source_root_sha256':sha(src),'QA_root_sha256':sha(target),'QA_root_bytes':target.stat().st_size,'QA_growth_bytes':target.stat().st_size-src.stat().st_size,'default_growth_bytes':0,'new_default_services':0,'QA_observer_services':1,'QA_only_shared_library_sha256':sha(out/'write-gate.so'),'diff_paths':sorted(diff),'existing_native_binaries_unchanged':True,'v2':old['roots']['v2']};(E/(a+'-payloads.json')).write_text(json.dumps(record,indent=2)+'\n')
  finally:run(['umount',t])
 p=d/'cut.img';target=d/'root-v1.squashfs';offset=194*1024**2
 with p.open('r+b') as f:
  f.seek(offset)
  with target.open('rb') as r:shutil.copyfileobj(r,f)
  f.flush();os.fsync(f.fileno())
 with p.open('rb') as f:
  f.seek(offset);left=target.stat().st_size;h=hashlib.sha256()
  while left:b=f.read(min(left,1048576));assert b;left-=len(b);h.update(b)
 assert h.hexdigest()==record['QA_root_sha256']
 (E/(a+'-prepared.exit')).write_text('0\n');print('ABCUT_PREPARED',a,flush=True)
