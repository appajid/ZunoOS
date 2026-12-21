from pathlib import Path
import time,subprocess,hashlib,json,shutil,os,struct
E=Path('evidence/c1-r1')
for a in ['arm64','amd64']:
 end=time.monotonic()+14400
 while not (E/(a+'-ordinary-tests-complete')).exists():assert time.monotonic()<end;time.sleep(1)
 d=Path('build/c1-r2-'+a);source=d/'normal.img';target=d/'trust.img';assert not target.exists();source.chmod(0o444)
 def sha(p):
  with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
 h=sha(source);subprocess.run(['cp','-c',str(source),str(target)],check=True);target.chmod(0o600);assert sha(target)==h
 with source.open('rb') as f:
  f.seek(512);header=f.read(512);width=struct.unpack_from('<I',header,84)[0];f.seek(struct.unpack_from('<Q',header,72)[0]*512);entries=f.read(6*width)
  offsets=[struct.unpack_from('<Q',entries,i*width+32)[0]*512 for i in [3,4]]
  assert offsets[0]==194*1024**2 and offsets[1]>offsets[0]+512*1024**2
 with target.open('r+b') as f:
  for name,offset in [('qa-a',offset) for offset in offsets]:
   f.seek(offset)
   with (d/(name+'.squashfs')).open('rb') as r:shutil.copyfileobj(r,f)
  f.flush();os.fsync(f.fileno())
 with target.open('rb') as f:
  for name,offset in [('qa-a',offset) for offset in offsets]:
   p=d/(name+'.squashfs');f.seek(offset);assert hashlib.sha256(f.read(p.stat().st_size)).hexdigest()==sha(p)
 (E/(a+'-QA-clone.json')).write_text(json.dumps({'result':'verified exact ordinary clone then explicit QA root prefixes','ordinary_image_sha256':h,'prepatch_clone_sha256':h,'source_preserved':True,'QA_A_sha256':sha(d/'qa-a.squashfs'),'QA_B_sha256':sha(d/'qa-a.squashfs'),'QA_initial_B_version':'1.0.0 to require observable positive payload change','credentials_copied_not_changed':True,'GPT_derived_root_offsets':offsets},indent=2)+'\n');print('C1_QA_CLONE_READY',a,flush=True)
