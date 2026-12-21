#!/usr/bin/env python3
"""Independent read-only slot, boot-state, old-cache and user-data audit."""
import sys,subprocess,json,hashlib,tempfile,stat
from pathlib import Path
arch,label,kind=sys.argv[1:];assert arch in ['arm64','amd64'] and kind in ['legacy-valid','legacy-badapp','native-valid'];assert all(x.islower() or x=='-' for x in label)
out=Path(f'build/m10-ab4-{arch}');image=out/f'{label}.img';ev=Path('evidence/m10-ab2');assert image.is_file() and not image.is_symlink()
def run(*a):return subprocess.check_output(a,text=True).strip()
def region(offset,n):
 h=hashlib.sha256()
 with image.open('rb') as f:
  f.seek(offset)
  while n:
   b=f.read(min(n,4194304));assert b;h.update(b);n-=len(b)
 return h.hexdigest()
meta=json.loads((out/'payload-image-hashes.json').read_text());base=json.loads(Path(f'build/m9-{arch}/payload-image-hashes.json').read_text())['v1'] if kind.startswith('legacy') else meta['v1'];candidate=meta['badapp' if kind=='legacy-badapp' else 'v2']
assert region(194*1048576,base['bytes'])==base['sha256'],'slot A changed'
assert region(1218*1048576,candidate['bytes'])==candidate['sha256'],'slot B payload mismatch'
loop=run('losetup','--find','--show','--partscan','--read-only',str(image));mounts=[];temporary=tempfile.TemporaryDirectory()
try:
 t=temporary.name
 if True:
  r=Path(t)/'state';b=Path(t)/'boot';r.mkdir();b.mkdir()
  subprocess.run(['e2fsck','-fn',loop+'p6'],check=True)
  for part,d,opts in [(6,r,'ro,noload'),(3,b,'ro')]:subprocess.run(['mount','-o',opts,loop+f'p{part}',str(d)],check=True);mounts.append(d)
  u=r/'zuno-user';assert (u/'m10-upgrade-note.txt').read_bytes()==b'M10 signed migration document\n';assert (u/'update-persistence.txt').read_bytes()==b'This native user file must survive updates and fallback.\n';assert (r/'user/persistence-token').read_bytes()==b'ZUNO_M9_PERSISTENT_DATA_V1\n';assert (r/'schema').read_bytes()==b'1\n'
  before=json.loads((out/f'{label}-user-before.json').read_text())
  # Existing regular document bytes and private modes must survive the full scenario.
  for name,row in before.items():
   if row['type']==stat.S_IFREG and not any(x.startswith('.') for x in Path(name).parts):
    f=u/name;s=f.stat();assert hashlib.sha256(f.read_bytes()).hexdigest()==row['sha256'] and s.st_uid==row['uid'] and stat.S_IMODE(s.st_mode)==row['mode'],name
  subprocess.run(['python3','scripts/m103-user-tree.py',str(r/'apps'),str(out/f'{label}-legacy-apps-after.json')],check=True)
  assert (out/f'{label}-legacy-apps-after.json').read_bytes()==(out/f'{label}-legacy-apps-before.json').read_bytes(),'legacy cache changed'
  env=run('grub-editenv',str(b/'grub/grubenv'),'list');serial='\n'.join(p.read_text(errors='replace') for p in sorted(ev.glob(f'{arch}-{label}-*.serial.log')))
  boot_config=(b/'grub/grub.cfg').read_text();assert boot_config.count('systemd.gpt_auto=0')==1
  assert 'efi.mount' not in serial and 'Failed to mount' not in serial,'unexpected automatic/failed mount'
  case='failed-boot' if kind=='legacy-badapp' else 'valid';assert f'PASS case={case}' in serial
  if kind=='legacy-badapp':
   assert 'HEALTH_FAILED slot=B version=badapp' in serial and 'HEALTHY slot=A version=v1' in serial and 'B_TRY=1' in env
  else:
   assert 'HEALTHY slot=B version=v2' in serial and 'builtin_verified=true' in serial and 'B_TRY=0' in env
   assert (u/'ab-note.txt').read_bytes()==b'Signed desktop document';assert not (u/'ab-trash.txt').exists()
   assert any(p.is_file() and p.read_bytes()==b'Temporary note' for p in (u/'.Trash').iterdir()),'native Trash write missing'
   for marker in ['M110_A11Y_GUI_VERIFIED mode=settings','M109_CLIENT_CHECKS=52 PASS','ZUNO_M5 FILE_READ','readonly=1 fd_closed=1','AUTH_SUCCESS','FILE_ACTION kind=4 ok=1']:assert marker in serial,marker
  if kind=='native-valid':assert 'CONFIRM_RETRY' in serial,'retry path not exercised in final current-slot run'
  record={'confirmation_retry_observed':'CONFIRM_RETRY' in serial,'result':'verified','bios_explicit_mounts':True,'grub_cfg_sha256':hashlib.sha256(boot_config.encode()).hexdigest(),'arch':arch,'scenario':kind,'slot_a_unchanged_sha256':base['sha256'],'slot_b_exact_sha256':candidate['sha256'],'existing_documents_preserved':True,'old_app_cache_bytes_and_metadata_unchanged':True,'native_saved_note_and_trash_verified':kind!='legacy-badapp','grubenv':env,'physical_arm64':'pending','profile':'QEMU-only native signed-slot integration; optional Wine layer excluded'}
  (ev/f'{arch}-{label}-audit.json').write_text(json.dumps(record,indent=2)+'\n');print('M10_AB2_INDEPENDENT_AUDIT_PASS',arch,kind)
finally:
 for d in reversed(mounts):subprocess.run(['umount',str(d)],check=True)
 subprocess.run(['losetup','-d',loop],check=True)
 temporary.cleanup()
