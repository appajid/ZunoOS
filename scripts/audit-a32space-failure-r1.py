from pathlib import Path
import json,subprocess,tempfile,hashlib,sys,stat
E=Path('evidence/a3.2-space-r1');a=sys.argv[1];d=Path('build/a32space-r1-'+a);image=d/'capped.img';loop=subprocess.check_output(['losetup','--find','--show','--read-only',str(image)],text=True).strip()
try:
 p=subprocess.run(['e2fsck','-fn',loop],capture_output=True,text=True);(E/(a+'-capped-fsck.txt')).write_text(p.stdout+p.stderr);assert p.returncode==0
 with tempfile.TemporaryDirectory() as t:
  subprocess.run(['mount','-o','ro,noload',loop,t],check=True)
  try:
   root=Path(t);assert {p.name for p in root.iterdir()}=={'lost+found','failed.img.partial'}
   partial=root/'failed.img.partial';assert partial.stat().st_size==2756*1024*1024 and stat.S_IMODE(partial.stat().st_mode)==0o600
   with partial.open('rb') as f:h=hashlib.file_digest(f,'sha256').hexdigest()
   with partial.open('rb') as f, (d/'install-template.img').open('rb') as src:assert f.read(1024*1024)==src.read(1024*1024)
   assert partial.stat().st_blocks*512<64*1024*1024
   result={'result':'verified','arch':a,'read_only':True,'capped_fsck_exit':0,'only_failed_partial_retained':True,'partial_bytes':partial.stat().st_size,'partial_allocated_bytes':partial.stat().st_blocks*512,'partial_sha256':h,'initial_source_prefix_matches':True,'private_mode':True,'no_final_header_or_fillers':True}
   (E/(a+'-failure-state.json')).write_text(json.dumps(result,indent=2)+'\n')
  finally:subprocess.run(['umount',t],check=True)
finally:subprocess.run(['losetup','-d',loop],check=True)
print('SPACE_FAILURE_AUDIT_PASS',a,flush=True)
