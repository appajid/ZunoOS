from pathlib import Path
import subprocess,tempfile,json,hashlib
E=Path('evidence/a3.2-copy-r1');rows={}
for a in ['arm64','amd64']:
 d=Path('build/a32copy-r1-'+a);sdk=Path('/var/tmp/zuno-compiler.m4-'+a)
 (sdk/'tmp/copy-write-gate.cpp').write_bytes(Path('tests/a32copy/write-gate.cpp').read_bytes())
 (sdk/'out-a32copy-r1').mkdir()
 subprocess.run(['chroot',str(sdk),'c++','-std=c++20','-Os','-Wall','-Wextra','-Werror','-shared','-fPIC','/tmp/copy-write-gate.cpp','-o','/out-a32copy-r1/copy-write-gate.so','-ldl'],check=True)
 for mode in ['cut','retry']:
  loop=subprocess.check_output(['losetup','--find','--show','--partscan',str(d/(mode+'-stage.img'))],text=True).strip();dev=loop+('p1' if a=='amd64' else '')
  with tempfile.TemporaryDirectory() as t:
   mounted=False
   try:
    subprocess.run(['mount',dev,t],check=True);mounted=True;root=Path(t)
    for n in ['zuno-provision','zuno-install']:
     dest=root/'usr/bin'/n;subprocess.run(['install','-m755',str(d/n),str(dest)],check=True);assert dest.read_bytes()==(d/n).read_bytes()
    for old in ['usr/lib/zunoos/m12-install-fixture','usr/lib/zunoos/m9-test-agent','usr/lib/zunoos/zuno-install']:
     p=root/old
     if p.is_file():p.unlink()
    for key,value in [('arch',a),('mode',mode)]:(root/('etc/copy-'+key)).write_text(value+'\n')
    subprocess.run(['install','-m755','tests/a32copy/init.sh',str(root/'usr/lib/zunoos/copy-init')],check=True)
    if mode=='cut':
     subprocess.run(['install','-m755',str(sdk/'out-a32copy-r1/copy-write-gate.so'),str(root/'usr/lib/zunoos/copy-write-gate.so')],check=True)
    else:assert not (root/'usr/lib/zunoos/copy-write-gate.so').exists()
    rows[a+'-'+mode]={'tools_match':True,'QA_hooks':mode=='cut'};subprocess.run(['sync','-f',t],check=True)
   finally:
    if mounted:subprocess.run(['umount',t],check=True)
    subprocess.run(['losetup','-d',loop],check=True)
(E/'stage-preparation.json').write_text(json.dumps(rows,indent=2)+'\n');print('SPACE_STAGES_READY')
