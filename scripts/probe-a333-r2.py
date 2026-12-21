from pathlib import Path
import subprocess,json,tempfile,shutil
E=Path('evidence/a3.3.3-r1');plan=json.loads((E/'planned-matrix.json').read_text())['cases']
def run(x,**kw):return subprocess.run(x,check=True,**kw)
for a in ['arm64','amd64']:
 sdk=Path('/var/tmp/zuno-compiler.m4-'+a);d=Path('build/a333-r2-'+a).resolve();mounts=[];rows=[]
 try:
  (sdk/'usr/lib/zunoos/a333/roles').mkdir(parents=True,exist_ok=True)
  for source,target in [(d/'role-policy',sdk/'usr/lib/zunoos/a333/roles'),(d/'bundles',sdk/'state/inbox'),(Path('/proc'),sdk/'proc'),(Path('/dev'),sdk/'dev'),(Path('/sys'),sdk/'sys')]:run(['mount','--bind',str(source),str(target)]);mounts.append(target)
  run(['mount','-t','tmpfs','-o','size=32M','tmpfs',str(sdk/'run')]);mounts.append(sdk/'run')
  for c in plan:
   with tempfile.TemporaryDirectory() as td:
    src=d/'bundles/policies'/c['policy']
    if c['policy']=='broken':src=Path(td)/'broken';shutil.copytree(d/'bundles/policies/root-new',src);(src/'fresh.crl.pem').unlink()
    target=sdk/'usr/lib/zunoos/a332';run(['mount','--bind',str(src),str(target)])
    try:p=subprocess.run(['chroot',str(sdk),'/out-a333-r2/zuno-trust-qa',c['kind'],c['name']],capture_output=True,text=True,timeout=45)
    finally:run(['umount',str(target)])
    row={**c,'exit':p.returncode,'stdout':p.stdout,'stderr':p.stderr};rows.append(row);print('A333_NATIVE_CASE',a,c['view'],c['kind'],c['name'],p.returncode,flush=True);assert p.returncode==c['expected'],row
  (E/(a+'-native-matrix.json')).write_text(json.dumps({'result':'verified native rotation matrix','case_count':len(rows),'cases':rows},indent=2)+'\n')
 finally:
  for p in reversed(mounts):run(['umount',str(p)])
 print('A333_NATIVE_PASS',a,flush=True)
