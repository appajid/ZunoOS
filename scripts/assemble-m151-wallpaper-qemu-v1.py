from pathlib import Path
import subprocess,sys,os,hashlib,json
arch=sys.argv[1];root=Path(__file__).resolve().parents[1];os.chdir(root)
d=root/f'build/m151-wallpaper-library-v1-{arch}';e=root/'evidence/m15.1-wallpaper-library-v1'
assert (e/f'{arch}-root-ready.exit').read_text().strip()=='0'
src=root/f'build/m1410-r2-{arch}/installed.img';dst=d/'desktop-test.img';assert not dst.exists()
subprocess.run(['cp','-c',str(src),str(dst)],check=True);dst.chmod(0o600)
payload=d/'root-v1.squashfs';assert payload.stat().st_size<1024**3
with dst.open('r+b') as out:
 out.seek(194*1024**2)
 with payload.open('rb') as f:
  while b:=f.read(1024**2):out.write(b)
 left=1024**3-payload.stat().st_size
 while left:
  n=min(left,1024**2);out.write(bytes(n));left-=n
 out.flush();os.fsync(out.fileno())
# Read the complete new slot back independently before booting it.
with dst.open('rb') as f:
 f.seek(194*1024**2);remaining=payload.stat().st_size;h=hashlib.sha256()
 while remaining:
  b=f.read(min(1024**2,remaining));assert b;remaining-=len(b);h.update(b)
with payload.open('rb') as f:expected=hashlib.file_digest(f,'sha256').hexdigest()
assert h.hexdigest()==expected
(e/f'{arch}-assembly.json').write_text(json.dumps({'scope':'wallpaper feature test only, not accepted system release','baseline':str(src.resolve()),'test_image':str(dst.resolve()),'root_bytes':payload.stat().st_size,'slot_A_root_readback_sha256':expected,'original_baseline_unchanged':True},indent=2)+'\n')
print('WALLPAPER_TEST_SLOT_READBACK_PASS',arch,flush=True)
