from pathlib import Path
import json,hashlib,subprocess,shutil,tempfile
import importlib.util
spec=importlib.util.spec_from_file_location("a32package",Path("scripts/verify-a32-package.py"));module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);verify=module.verify

E=Path('evidence/a3.2-r2');pins={};records={}
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
for a in ['arm64','amd64']:
 d=Path('build/a32-r2-'+a);package=d/'package';package.mkdir();src=Path('build/a24-r3-'+a+'/install-template.img');template=d/'install-template.img'
 subprocess.run(['cp','-c',str(src),str(template)],check=True);template.chmod(0o444)
 old=json.loads(Path('evidence/a2.4-r3/template-pins.json').read_text())[a];assert sha(template)==old['sha256']
 for name in ['zuno-provision','zuno-install']:
  p=package/name;p.write_bytes((d/name).read_bytes());p.chmod(0o555)
 (package/'README.txt').write_bytes(Path('provisioning/README.txt').read_bytes());(package/'install-source.pin').write_text(a+' '+old['sha256']+'\n')
 files={p.name:{'bytes':p.stat().st_size,'sha256':sha(p)} for p in package.iterdir()}
 manifest={'format':'ZUNO_INSTALL_TOOLS_V1','arch':a,'files':files,'template':{'name':'install-template.img','bytes':template.stat().st_size,'sha256':old['sha256']},'trust':'locally pinned engineering inventory; production signing remains A3.3','QA_hooks_included':False,'credentials_included':False}
 (package/'candidate.json').write_text(json.dumps(manifest,indent=2)+'\n');pin=sha(package/'candidate.json');verify(package,a,pin,template)
 (d/'base-image.sha256').write_text(old['sha256']+'  '+str(template.resolve())+'\n')
 tests=[]
 with tempfile.TemporaryDirectory(prefix='a32-package-',dir=d) as td:
  temp=Path(td)
  for kind in ['wrong-arch','changed-binary','missing-binary','changed-manifest','wrong-template']:
   copy=temp/kind;shutil.copytree(package,copy);supplied=template;requested=a
   if kind=='wrong-arch':requested='amd64' if a=='arm64' else 'arm64'
   if kind=='changed-binary':
    p=copy/'zuno-provision';p.chmod(0o600);b=bytearray(p.read_bytes());b[-1]^=1;p.write_bytes(b)
   if kind=='missing-binary':(copy/'zuno-install').unlink()
   if kind=='changed-manifest':(copy/'candidate.json').write_text('{}')
   if kind=='wrong-template':supplied=temp/'not-template';supplied.write_bytes(b'wrong source')
   try:verify(copy,requested,pin,supplied)
   except (ValueError,FileNotFoundError):tests.append({'case':kind,'refused':True})
   else:raise AssertionError(kind+' passed')
 for p in package.iterdir():p.chmod(0o555 if p.name.startswith('zuno-') else 0o444)
 records[a]={'result':'verified','package':str(package.resolve()),'inventory_sha256':pin,'template_sha256':old['sha256'],'negative_cases':tests,'package_bytes':sum(p.stat().st_size for p in package.iterdir()),'unsigned_engineering_inventory':True};pins[a]=pin
(E/'package-verification.json').write_text(json.dumps(records,indent=2)+'\n');(E/'package-pins.json').write_text(json.dumps(pins,indent=2)+'\n');print('A32_PACKAGES_AND_REFUSALS_PASS')
