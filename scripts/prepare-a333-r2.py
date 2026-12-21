from pathlib import Path
import subprocess,tempfile,shutil,json,hashlib,os,stat
E=Path('evidence/a3.3.3-r1')
def run(x,**kw):return subprocess.run(x,check=True,**kw)
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def tree(root):
 out={}
 for p in root.rglob('*'):
  st=p.lstat()
  if p.is_symlink():out[str(p.relative_to(root))]={'link':os.readlink(p)}
  elif p.is_file():out[str(p.relative_to(root))]={'sha256':sha(p),'bytes':st.st_size,'mode':stat.S_IMODE(st.st_mode),'uid':st.st_uid,'gid':st.st_gid}
 return out
for a in ['arm64','amd64']:
 d=Path('build/a333-r2-'+a);src=Path('build/a32abrollback-r2-'+a);prior=json.loads(Path('evidence/a3.2-abrollback-r2',a+'-payloads.json').read_text());assert sha(src/'root-v1.squashfs')==prior['roots']['v1']['sha256']
 with tempfile.TemporaryDirectory(prefix='a332-root-') as td:
  run(['mount','-t','tmpfs','-o','size=1800M','tmpfs',td]);t=Path(td)
  try:
   local=t/'in.squashfs';shutil.copyfile(src/'root-v1.squashfs',local);root=t/'root';run(['unsquashfs','-no-progress','-d',str(root),str(local)],stdout=subprocess.DEVNULL);local.unlink();before=tree(root)
   for source,name in [(d/'zuno-trust-qa','zuno-trust-qa'),(Path('tests/a333-r1/agent.sh'),'abqa-agent'),(Path('tests/a333-r1/matrix.sh'),'a333-matrix.sh')]:run(['install','-m755',str(source),str(root/'usr/lib/zunoos'/name)])
   policy=root/'usr/lib/zunoos/a332';shutil.copytree(d/'public-policy',policy)
   for p in policy.iterdir():p.chmod(0o644);os.chown(p,0,0)
   shutil.copyfile(policy/'rauc-fresh.conf',root/'etc/rauc/system.conf')
   roles=root/'usr/lib/zunoos/a333/roles';shutil.copytree(d/'role-policy',roles)
   for rp in roles.rglob('*'):
    rp.chmod(0o755 if rp.is_dir() else 0o644);os.chown(rp,0,0)
   unit=root/'etc/systemd/system/zuno-abqa.service';unit.write_text(unit.read_text().replace('MemoryMax=32M','MemoryMax=64M'))
   sdk=Path('/var/tmp/zuno-compiler.m4-'+a)
   if not (root/'usr/bin/unsquashfs').exists():run(['install','-m755',str(sdk/'usr/bin/unsquashfs'),str(root/'usr/bin/unsquashfs')])
   # Preserve existing libraries; copy only a missing direct dependency from the ABI-matched SDK.
   for p in (sdk/'usr/lib'/('aarch64-linux-gnu' if a=='arm64' else 'x86_64-linux-gnu')).glob('lib*.so*'):
    if p.name.startswith(('liblz4.so','liblzo2.so','liblzma.so','libzstd.so','libxxhash.so')) and not (root/p.relative_to(sdk)).exists():
     dest=root/p.relative_to(sdk);dest.parent.mkdir(parents=True,exist_ok=True)
     if p.is_symlink():dest.symlink_to(os.readlink(p))
     else:shutil.copy2(p,dest)
   after=tree(root);diff=sorted(n for n in before.keys()|after.keys() if before.get(n)!=after.get(n));assert all(n.startswith(('usr/lib/zunoos/a332','usr/lib/zunoos/a333','usr/lib/zunoos/zuno-trust-qa','usr/lib/zunoos/abqa-agent','usr/bin/unsquashfs','usr/lib/aarch64-linux-gnu/lib','usr/lib/x86_64-linux-gnu/lib')) or n in ['etc/rauc/system.conf','etc/systemd/system/zuno-abqa.service'] for n in diff),diff
   v=subprocess.run(['chroot',str(root),'/usr/bin/unsquashfs','-version'],capture_output=True,text=True);assert 'unsquashfs version' in v.stdout and v.returncode in [0,1],(v.returncode,v.stderr)
   run(['chroot',str(root),'/usr/bin/zuno-app-runtime','verify'],stdout=subprocess.DEVNULL)
   out=t/'root.squashfs';run(['mksquashfs',str(root),str(out),'-comp','gzip','-Xcompression-level','1','-b','131072','-processors','2','-noappend','-no-progress'],stdout=subprocess.DEVNULL);target=d/'root-qa.squashfs';assert not target.exists();shutil.copyfile(out,target);target.chmod(0o444)
   record={'source_root_sha256':sha(src/'root-v1.squashfs'),'root_sha256':sha(target),'root_bytes':target.stat().st_size,'QA_growth_bytes':target.stat().st_size-(src/'root-v1.squashfs').stat().st_size,'default_shipping_growth_bytes':0,'diff_paths':diff,'files':{n:after[n] for n in diff},'private_keys_included':False}
   (E/(a+'-qa-root.json')).write_text(json.dumps(record,indent=2)+'\n')
  finally:run(['umount',td])
 print('A333_QA_ROOT_READY',a,flush=True)
