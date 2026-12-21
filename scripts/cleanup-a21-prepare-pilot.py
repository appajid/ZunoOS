from pathlib import Path
import subprocess,json,hashlib,shutil
E=Path('evidence/a2.1-r3');records=[]
for a in ['arm64','amd64']:
 p=Path(f'build/a21-r5-{a}/case.img').resolve()
 loops=subprocess.check_output(['losetup','-j',str(p)],text=True).splitlines()
 for row in loops:
  dev=row.split(':',1)[0]
  mounts=subprocess.run(['findmnt','-rn','-S',dev+'p3','-o','TARGET'],capture_output=True,text=True).stdout.splitlines()
  for m in mounts:
   assert m.startswith('/tmp/tmp.'),m;subprocess.run(['umount',m],check=True);Path(m).rmdir()
  subprocess.run(['losetup','-d',dev],check=True);records.append({'source':str(p),'detached':dev,'unmounted':mounts})
# Wrong-profile sidecar write affected ARM R4 only. Recover its original exact
# bytes from the failed R4 disk's boot-state file and its recorded runtime hash.
d=Path('build/a21-r4-arm64');expected=json.loads(Path('evidence/a2.1-r2/runtime-ready-r4.json').read_text())['profiles']['arm64']['observer_sha256']
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
if sha(d/'observer-initrd.img')!=expected:
 existing=subprocess.check_output(['losetup','-j',str((d/'case.img').resolve())],text=True).splitlines()
 assert len(existing)<=1
 loop=existing[0].split(':',1)[0] if existing else subprocess.check_output(['losetup','--find','--show','--partscan','--read-only',str(d/'case.img')],text=True).strip()
 mount=Path('/tmp/a21-sidecar-recovery');mount.mkdir(exist_ok=True)
 try:
  subprocess.run(['mount','-o','ro',loop+'p3',str(mount)],check=True)
  p=mount/'a21-observer-initrd';assert sha(p)==expected
  (d/'observer-initrd.img').rename(d/'observer-initrd.wrong-profile-pilot.img')
  shutil.copyfile(p,d/'observer-initrd.img');assert sha(d/'observer-initrd.img')==expected
 finally:
  
  if subprocess.run(['mountpoint','-q',str(mount)]).returncode==0:subprocess.run(['umount',str(mount)],check=True)
  subprocess.run(['losetup','-d',loop],check=True);mount.rmdir()
 records.append({'restored':str(d/'observer-initrd.img'),'from':'immutable file inside R4 boot-state partition','sha256':expected,'wrong_bytes_preserved':str(d/'observer-initrd.wrong-profile-pilot.img')})
(E/'prepare-pilot-recovery.json').write_text(json.dumps({'result':'verified','records':records,'sidecar_metadata':'R4 arm64-sidecar.json was overwritten by the pilot; retained as overwritten, authoritative original hash is runtime-ready-r4.json; no original-byte equivalence claim for that JSON'},indent=2)+'\n')
print('A21_PREPARE_PILOT_CLEANED_AND_SIDECAR_RESTORED')
