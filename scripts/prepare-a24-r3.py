from pathlib import Path
import subprocess,tempfile,os,json
E=Path('evidence/a2.4-r3')
for a in ['arm64','amd64']:
 d=Path('build/a24-r3-'+a)
 for image,part in [('install-template.img','p6'),('stage.img','p1' if a=='amd64' else '')]:
  loop=subprocess.check_output(['losetup','--find','--show','--partscan',str(d/image)],text=True).strip()
  with tempfile.TemporaryDirectory() as t:
   try:
    subprocess.run(['mount',loop+part,t],check=True);r=Path(t)
    if part=='p6':
     assert not list((r/'zuno-user').iterdir()) and not list((r/'zuno-app').iterdir())
     marker=r/'user/persistence-token';marker.write_bytes(b'ZUNO_M9_PERSISTENT_DATA_V1\n');marker.chmod(0o600)
     assert (r/'schema').read_bytes()==b'1\n'
     (E/(a+'-seed-health.json')).write_text(json.dumps({'empty_user_and_app_storage':True,'required_internal_health_marker':True,'schema':1,'no_credentials_in_marker':True})+'\n')
    else:
     for name in ['zuno-provision','zuno-install']:subprocess.run(['install','-m755',str(d/name),str(r/'usr/bin'/name)],check=True)
     subprocess.run(['install','-m755','tests/a24/install-init-r3.sh',str(r/'usr/lib/zunoos/a24-install-init')],check=True)
     (r/'etc/a24-arch').write_text(a+'\n')
     for name in ['usr/lib/zunoos/m12-install-fixture','usr/lib/zunoos/m9-test-agent']:
      p=r/name
      if p.is_file():p.unlink()
    subprocess.run(['sync','-f',t],check=True)
   finally:subprocess.run(['umount',t],check=True);subprocess.run(['losetup','-d',loop],check=True)
 print('A24_R3_PREPARED',a,flush=True)
assert not subprocess.check_output(['losetup','-a'],text=True).strip()
subprocess.run(['sync'],check=True);subprocess.run(['mount','-o','remount,ro','/'],check=True)
(E/'compiler-preparation-clean.json').write_text(json.dumps({'loops_detached':True,'root_readonly':True})+'\n')
subprocess.run(['sync'],check=True);subprocess.run(['poweroff','-f'],check=True)
