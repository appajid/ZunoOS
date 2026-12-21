from pathlib import Path
import subprocess,tempfile,json,hashlib,shutil,os
E=Path('evidence/c2-r1')
def run(a,**kw):return subprocess.run(a,check=True,**kw)
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
for a in ['arm64','amd64']:
 d=Path('build/c2-r1-'+a);out=d/'media-r4';assert (E/(a+'-media-r4-cloned')).exists();old=json.loads((E/(a+'-media-r3.json')).read_text());source=Path('build/c1-r2-'+a)/'install-stage.img';sl=subprocess.check_output(['losetup','--find','--show','--read-only','--partscan',str(source)],text=True).strip();ml=subprocess.check_output(['losetup','--find','--show','--partscan',str(out/'rescue.img')],text=True).strip()
 with tempfile.TemporaryDirectory() as td:
  t=Path(td);src=t/'src';m=t/'root';src.mkdir();m.mkdir();run(['mount','-o','ro',sl+('p1' if a=='amd64' else ''),str(src)]);run(['mount',ml+'p3',str(m)])
  try:
   p=src/'usr/bin/ln';assert p.is_file() and not p.is_symlink();shutil.copy2(p,m/'usr/bin/ln');run(['chroot',str(m),'/usr/bin/ln','--version'],stdout=subprocess.DEVNULL)
   old['closure_files']['/usr/bin/ln']={'sha256':sha(p),'bytes':p.stat().st_size,'provenance':'coreutils from matching C1 native stage; dependency closure already present'}
   inv={str(p.relative_to(m)):{'bytes':p.stat().st_size,'sha256':sha(p),'mode':p.stat().st_mode&511} for p in sorted(m.rglob('*')) if p.is_file() and not p.is_symlink()};(E/(a+'-media-r4-files.json')).write_text(json.dumps(inv,indent=2)+'\n');used=int(subprocess.check_output(['du','-sm',str(m)],text=True).split()[0]);run(['sync','-f',str(m)])
  finally:
   run(['umount',str(m)]);run(['umount',str(src)]);run(['losetup','-d',ml]);run(['losetup','-d',sl])
 for name,label in [('work.img','ZUNOWORK'),('unsupported.img','C2FAT')]:
  run(['mkfs.ext4','-q','-F','-m0','-L',label,str(out/name)] if name=='work.img' else ['mkfs.vfat','-F32','-n',label,str(out/name)],stdout=subprocess.DEVNULL)
 (out/'rescue.img').chmod(0o444);old.update({'result':'assembled with missing console ln utility corrected; runtime qualification pending','media_sha256':sha(out/'rescue.img'),'profile':str(out),'media_allocated_bytes':(out/'rescue.img').stat().st_blocks*512,'rescue_root_used_MiB':used,'inherited_R3_media_sha256':old['media_sha256'],'R3_runtime':'unaccepted: test harness lacked ln; no product first-party code change'})
 (E/(a+'-media-r4.json')).write_text(json.dumps(old,indent=2)+'\n');print('C2_MEDIA_R4_PATCHED',a,flush=True)
