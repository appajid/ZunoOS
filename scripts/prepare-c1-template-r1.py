from pathlib import Path
import subprocess,json,hashlib,tempfile,shutil,os
E=Path('evidence/c1-r1')
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def run(x,**kw):return subprocess.run(x,check=True,**kw)
for a in ['arm64','amd64']:
 d=Path('build/c1-r2-'+a);old=Path('build/a32-r2-'+a);meta=json.loads((old/'package/candidate.json').read_text());src=old/'install-template.img';assert sha(src)==meta['template']['sha256'];target=d/'install-template.img';assert not target.exists();run(['cp','--reflink=auto','--sparse=always',str(src),str(target)]);target.chmod(0o600)
 with target.open('r+b') as f:
  for name,offset in [('ordinary-a',194*1024**2),('ordinary-b',706*1024**2)]:
   p=d/(name+'.squashfs');f.seek(offset)
   with p.open('rb') as r:shutil.copyfileobj(r,f)
  f.flush();os.fsync(f.fileno())
 with target.open('rb') as f:
  for name,offset in [('ordinary-a',194*1024**2),('ordinary-b',706*1024**2)]:p=d/(name+'.squashfs');f.seek(offset);assert hashlib.sha256(f.read(p.stat().st_size)).hexdigest()==sha(p)
 h=sha(target);target.chmod(0o444);package=d/'package';package.mkdir()
 for n in ['zuno-install','zuno-provision']:shutil.copyfile(d/n,package/n);(package/n).chmod(0o555)
 (package/'README.txt').write_bytes(Path('provisioning/README.txt').read_bytes());(package/'install-source.pin').write_text(a+' '+h+'\n');files={p.name:{'bytes':p.stat().st_size,'sha256':sha(p)} for p in package.iterdir()}
 m={'format':'ZUNO_INSTALL_TOOLS_V1','arch':a,'files':files,'template':{'name':'install-template.img','bytes':target.stat().st_size,'sha256':h},'trust':'C1 isolated qualification; local operator-pinned installer; managed media C2 pending','QA_hooks_included':False,'credentials_included':False,'roots':{n:json.loads((E/(a+'-roots.json')).read_text())['roots'][n] for n in ['ordinary-a','ordinary-b']},'sources':{n:sha(Path(n)) for n in ['trust/main.cpp','updates-c1-r1/src/main.rs','installer/src/main.rs','provisioning/main.cpp']}}
 (package/'candidate.json').write_text(json.dumps(m,indent=2)+'\n');pin=sha(package/'candidate.json')
 import importlib.util
 spec=importlib.util.spec_from_file_location('vp','scripts/verify-a32-package.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);module.verify(package,a,pin,target)
 tests=[]
 with tempfile.TemporaryDirectory() as td:
  for kind in ['wrong-arch','changed-tool','missing-tool','changed-inventory','wrong-template']:
   p=Path(td)/kind;shutil.copytree(package,p);arch=a;image=target
   if kind=='wrong-arch':arch='amd64' if a=='arm64' else 'arm64'
   if kind=='changed-tool':(p/'zuno-provision').chmod(0o600);(p/'zuno-provision').write_bytes(b'changed')
   if kind=='missing-tool':(p/'zuno-install').unlink()
   if kind=='changed-inventory':(p/'candidate.json').write_text('{}')
   if kind=='wrong-template':image=Path(td)/'bad-template';image.write_bytes(b'bad')
   try:module.verify(p,arch,pin,image)
   except (ValueError,FileNotFoundError):tests.append({'case':kind,'refused':True})
   else:raise RuntimeError(kind+' accepted')
 for p in package.iterdir():p.chmod(0o555 if p.name.startswith('zuno-') else 0o444)
 # Dedicated curated installer fixture; independent rescue qualification remains C2.
 stage=d/'install-stage.img';run(['cp','--reflink=auto','--sparse=always',str(old/'retry-stage.img'),str(stage)]);stage.chmod(0o600);loop=subprocess.check_output(['losetup','--find','--show','--partscan',str(stage)],text=True).strip()
 try:
  with tempfile.TemporaryDirectory() as td:
   run(['mount',loop+('p1' if a=='amd64' else ''),td]);root=Path(td)
   try:
    for n in ['zuno-provision','zuno-install']:run(['install','-m755',str(package/n),str(root/'usr/bin'/n)])
    run(['install','-m755','tests/c1-r1/install-init.sh',str(root/'usr/lib/zunoos/c1-install-init')]);(root/'etc/zunoos/install-source.pin').write_text(a+' '+h+'\n');(root/'etc/zunoos/install-source.pin').chmod(0o644);run(['sync','-f',td])
   finally:run(['umount',td])
 finally:run(['losetup','-d',loop])
 for n in ['vmlinuz','initrd.img']:run(['cp','--reflink=auto','--sparse=always',str(old/n),str(d/n)]);(d/n).chmod(0o444)
 (E/(a+'-package.json')).write_text(json.dumps({'result':'verified current-template package and negative controls','inventory_sha256':pin,'template_sha256':h,'source_template_sha256':meta['template']['sha256'],'ordinary_A_B_root_hashes':m['roots'],'negative_controls':tests,'sources':m['sources'],'curated_installer_not_independent_rescue':True},indent=2)+'\n');print('C1_TEMPLATE_AND_INSTALL_STAGE_READY',a,flush=True)
