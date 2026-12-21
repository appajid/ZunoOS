from pathlib import Path
import subprocess,tempfile,json,hashlib
E=Path('evidence/a3.2-r2');assert (E/'package-verification.json').exists();rows={}
for a in ['arm64','amd64']:
 d=Path('build/a32-r2-'+a);package=d/'package'
 for mode in ['cut','retry']:
  loop=subprocess.check_output(['losetup','--find','--show','--partscan',str(d/(mode+'-stage.img'))],text=True).strip();device=loop+('p1' if a=='amd64' else '')
  with tempfile.TemporaryDirectory() as t:
   try:
    subprocess.run(['mount',device,t],check=True);root=Path(t)
    for name in ['zuno-provision','zuno-install']:
     subprocess.run(['install','-m755',str(package/name),str(root/'usr/bin'/name)],check=True);assert (root/'usr/bin'/name).read_bytes()==(package/name).read_bytes()
    for old in ['usr/lib/zunoos/m12-install-fixture','usr/lib/zunoos/m9-test-agent','usr/lib/zunoos/zuno-install']:
     p=root/old
     if p.is_file():p.unlink()
    subprocess.run(['install','-m755','tests/a32/install-init.sh',str(root/'usr/lib/zunoos/a32-install-init')],check=True)
    (root/'etc/a32-arch').write_text(a+'\n');(root/'etc/a32-mode').write_text(mode+'\n')
    hooks={}
    if mode=='cut':
     for name in ['cryptsetup','losetup']:
      original=root/'usr/sbin'/name;real=root/'usr/lib/zunoos'/('a32-real-'+name);real.write_bytes(original.read_bytes());real.chmod(0o755);hooks[name]=hashlib.sha256(real.read_bytes()).hexdigest();original.unlink();subprocess.run(['install','-m755','tests/a32/tool-hook.sh',str(original)],check=True)
    else:
     assert all(not (root/'usr/lib/zunoos'/('a32-real-'+n)).exists() for n in ['cryptsetup','losetup'])
    rows[a+'-'+mode]={'packaged_tool_bytes_match':True,'QA_checkpoint_hooks':mode=='cut','real_external_tool_hashes':hooks}
    subprocess.run(['sync','-f',t],check=True)
   finally:subprocess.run(['umount',t],check=True);subprocess.run(['losetup','-d',loop],check=True)
(E/'stage-preparation.json').write_text(json.dumps(rows,indent=2)+'\n');print('A32_STAGES_READY',flush=True)
