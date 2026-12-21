"""Fresh ordinary candidate regression; never overwrite accepted profiles."""
from pathlib import Path
import subprocess, hashlib, json, os, sys
ROOT=Path(__file__).resolve().parents[1]
os.chdir(ROOT)
E=ROOT/'evidence/a1-r2'
def digest(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
 subprocess.run([sys.executable,'scripts/start-storage-builder.py','--check-storage'],check=True)
 accepted=json.loads((ROOT/'evidence/m15.2-r1/artifact-readback.json').read_text())['files']
 controller=ROOT/'scripts/test_m152_ordinary_r2.py'
 original=controller.read_text()
 derived=original.replace("E=Path('evidence/m15.2-r1');D=Path(f'build/m152-r1-{arch}').resolve()", "E=Path('evidence/a1-r2');D=Path(f'build/a1-r2-{arch}').resolve()")
 derived=derived.replace("wait('role=launcher width=1024 height=768');time.sleep(1)","wait('role=launcher width=1024 height=768 maximized=1 activated=1');time.sleep(1)")
 derived=derived.replace("    if cold:\n","    fresh('ZUNO_DESKTOP PAGE id=0',lambda:click(356,740))\n    if cold:\n",1)
 assert derived!=original
 target=ROOT/'scripts/test_a1_ordinary_r2.py'
 assert not target.exists();target.write_text(derived)
 inputs={};clones=[]
 for a in ['arm64','amd64']:
  source=ROOT/f'build/m152-r1-{a}/installed.img';ref=accepted[str(source.resolve())]
  assert source.stat().st_size==ref['bytes'] and digest(source)==ref['sha256']
  d=ROOT/f'build/a1-r2-{a}';d.mkdir(exist_ok=False)
  clone=d/'normal-plain-r2.img'
  subprocess.run(['cp','-c',str(source),str(clone)],check=True);clone.chmod(0o600)
  assert digest(clone)==ref['sha256']
  inputs[a]={'source':str(source.resolve()),'bytes':ref['bytes'],'sha256':ref['sha256'],'clone':str(clone.resolve())}
  (E/f'{a}-cases-ready.exit').write_text('0\n');clones.append(clone)
 (E/'input-identities.json').write_text(json.dumps(inputs,indent=2)+'\n')
 (E/'controller-derivation.json').write_text(json.dumps({'source':str(controller.relative_to(ROOT)),'source_sha256':digest(controller),'derived':str(target.relative_to(ROOT)),'derived_sha256':digest(target),'change':'new paths; initial launcher activated=1 plus fresh Home pointer acknowledgement before workflow; other inherited predicates unchanged'},indent=2)+'\n')
 for a in ['arm64','amd64']:
  with (E/f'{a}-controller.log').open('x') as f:
   r=subprocess.run([sys.executable,str(target),a],stdout=f,stderr=f)
  (E/f'{a}-controller.exit').write_text(str(r.returncode)+'\n')
  assert r.returncode==0,a
 for a,x in inputs.items():assert digest(Path(x['source']))==x['sha256'],a
 (E/'masters-unchanged.json').write_text(json.dumps({'result':'verified','inputs':inputs},indent=2)+'\n')
 for p in clones:
  h=digest(p);assert digest(p)==h;p.chmod(0o444)
  (E/(p.parent.name+'-readback.json')).write_text(json.dumps({'path':str(p.resolve()),'bytes':p.stat().st_size,'sha256':h,'reads':2},indent=2)+'\n')
 print('A1_FOUR_ORDINARY_WORKFLOWS_PASS',flush=True)
if __name__=='__main__':main()
