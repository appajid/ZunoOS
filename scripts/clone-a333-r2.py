from pathlib import Path
import json,hashlib,subprocess,shutil,os,time
for a in ['arm64','amd64']:
 end=time.monotonic()+1800
 while not Path('evidence/a3.3.3-r1',a+'-qa-root.json').exists():
  assert time.monotonic()<end;time.sleep(1)
 d=Path('build/a333-r2-'+a);src=Path('build/a32abrollback-r2-'+a)/'resume.img';prior=json.loads(Path('evidence/a3.2-abrollback-r2',a+'-artifact-verification.json').read_text());target=d/'trust.img';assert not target.exists()
 def sha(p):
  with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
 source_hash=sha(src);assert source_hash==prior['images']['resume']['sha256'];subprocess.run(['cp','-c',str(src),str(target)],check=True);target.chmod(0o600);assert sha(target)==source_hash
 root=d/'root-qa.squashfs';h=sha(root)
 with target.open('r+b') as f:
  f.seek(194*1024**2)
  with root.open('rb') as r:shutil.copyfileobj(r,f)
  f.flush();os.fsync(f.fileno())
 with target.open('rb') as f:f.seek(194*1024**2);assert hashlib.sha256(f.read(root.stat().st_size)).hexdigest()==h
 Path('evidence/a3.3.3-r1',a+'-input-identity.json').write_text(json.dumps({'source':str(src.resolve()),'source_sha256':source_hash,'QA_root_sha256':h,'clone_prepatch_sha256':source_hash,'QA_root_prefix_readback_verified':True,'source_preserved':True},indent=2)+'\n')
 print('A333_CLONE_READY',a,flush=True)
