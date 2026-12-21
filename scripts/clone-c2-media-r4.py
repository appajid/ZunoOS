from pathlib import Path
import subprocess,json,time
E=Path('evidence/c2-r1')
for a in ['arm64','amd64']:
 end=time.monotonic()+7200
 while not (E/(a+'-media-r3.json')).exists():assert time.monotonic()<end;time.sleep(2)
 d=Path('build/c2-r1-'+a);out=d/'media-r4';out.mkdir();subprocess.run(['cp','-c',str(d/'media-r3/rescue.img'),str(out/'rescue.img')],check=True);(out/'rescue.img').chmod(0o600)
 for n,size in [('work.img',16*1024**3),('unsupported.img',64*1024**2),('export-installed.img',2756*1024**2),('export-recovered.img',2756*1024**2)]:
  with (out/n).open('xb') as f:f.truncate(size)
  (out/n).chmod(0o600)
 (E/(a+'-media-r4-cloned')).write_text('ordinary read-only rescue media clone; fresh blank private work/export disks; not yet patched or qualified\n')
 print('C2_R4_CLONE_READY',a,flush=True)
