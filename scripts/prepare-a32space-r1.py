from pathlib import Path
import subprocess,tempfile,json,hashlib
E=Path('evidence/a3.2-space-r1');rows={}
for a in ['arm64','amd64']:
 d=Path('build/a32space-r1-'+a);sdk=Path('/var/tmp/zuno-compiler.m4-'+a)
 (sdk/'tmp/space-write-observer.cpp').write_bytes(Path('tests/a32space/write-observer.cpp').read_bytes())
 subprocess.run(['chroot',str(sdk),'c++','-std=c++20','-Os','-Wall','-Wextra','-Werror','-shared','-fPIC','/tmp/space-write-observer.cpp','-o','/out-a32space-r1/space-write-observer.so','-ldl'],check=True)
 cap=d/'capped.img';assert not cap.exists()
 with cap.open('xb') as f:f.truncate(3200*1024*1024)
 cap.chmod(0o600);subprocess.run(['mkfs.ext4','-q','-F','-m','0',str(cap)],check=True)
 for mode in ['failure','retry']:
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
    for key,value in [('arch',a),('mode',mode)]:(root/('etc/space-'+key)).write_text(value+'\n')
    subprocess.run(['install','-m755','tests/a32space/install-init.sh',str(root/'usr/lib/zunoos/space-init')],check=True)
    if mode=='failure':
     for n,hook in [('df','df-hook.sh'),('sha256sum','hash-hook.sh')]:
      p=root/'usr/bin'/n;real=root/'usr/lib/zunoos'/('space-real-'+n);real.write_bytes(p.read_bytes());real.chmod(0o755);p.unlink();subprocess.run(['install','-m755','tests/a32space/'+hook,str(p)],check=True)
     subprocess.run(['install','-m755',str(sdk/'out-a32space-r1/space-write-observer.so'),str(root/'usr/lib/zunoos/space-write-observer.so')],check=True)
    else:assert not (root/'usr/lib/zunoos/space-real-df').exists()
    rows[a+'-'+mode]={'tools_match':True,'QA_hooks':mode=='failure'};subprocess.run(['sync','-f',t],check=True)
   finally:
    if mounted:subprocess.run(['umount',t],check=True)
    subprocess.run(['losetup','-d',loop],check=True)
(E/'stage-preparation.json').write_text(json.dumps(rows,indent=2)+'\n');print('SPACE_STAGES_READY')
