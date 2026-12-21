from pathlib import Path
import subprocess,tempfile,json,hashlib,os,sys,stat
E=Path('evidence/a3.2-abtrial-r1');a=sys.argv[1];assert a in ['arm64','amd64'];d=Path('build/a32abtrial-r1-'+a);keys=json.loads(Path('config/a24-credentials.local.json').read_text())[a];image=d/'cut.img';assert stat.S_IMODE(image.stat().st_mode)==0o400;os.environ['DM_DISABLE_UDEV']='1'
loop=subprocess.check_output(['losetup','--find','--show','--read-only','--partscan',str(image)],text=True).strip();mapping='abcut-original-'+str(os.getpid());opened=False
try:
 part=loop+'p6';meta=json.loads(subprocess.check_output(['cryptsetup','luksDump','--dump-json-metadata',part],text=True));assert len(meta['keyslots'])==2
 backup=Path('build/a32cleanup-r1-'+a)/'installed.luks-header';assert stat.S_IMODE(backup.stat().st_mode)==0o600;assert json.loads(subprocess.check_output(['cryptsetup','luksDump','--dump-json-metadata',str(backup)],text=True))==meta
 assert subprocess.check_output(['cryptsetup','luksUUID',str(backup)],text=True)==subprocess.check_output(['cryptsetup','luksUUID',part],text=True)
 for name in ['disk','recovery']:
  subprocess.run(['cryptsetup','open','--test-passphrase','--key-file','-',part],input=keys[name].encode(),capture_output=True,check=True)
 subprocess.run(['cryptsetup','open','--readonly','--key-file','-',part,mapping],input=keys['disk'].encode(),capture_output=True,check=True);opened=True;subprocess.run(['dmsetup','mknodes',mapping],check=True,stdout=subprocess.DEVNULL);device='/dev/mapper/'+mapping
 header=subprocess.check_output(['dumpe2fs','-h',device],text=True,stderr=subprocess.DEVNULL);(E/(a+'-cut-filesystem.txt')).write_text(header)
 p=subprocess.run(['e2fsck','-fn',device],text=True,capture_output=True);(E/(a+'-cut-readonly-fsck.txt')).write_text(p.stdout+p.stderr);assert p.returncode in [0,4]
 with tempfile.TemporaryDirectory() as t:
  subprocess.run(['mount','-o','ro,noload',device,t],check=True)
  try:
   root=Path(t);receipt=(root/'rauc/update-receipt').read_text().split() if (root/'rauc/update-receipt').exists() else None
   assert receipt is not None
   if receipt is not None:assert len(receipt)==3 and receipt[1:]==['A','ready'] and len(receipt[0])==32
   base=json.loads(Path('evidence/a3.2-cleanup-r1',a+'-normal-state.json').read_text());assert (root/'identity/machine-id').read_text().strip()==base['machine_id'];assert hashlib.sha256((root/'identity/shadow').read_bytes()).hexdigest()==base['shadow_sha256'];assert (root/'zuno-user/a32-persistence.txt').read_bytes()==b'A32 saved safely'
   staging=(root/'rauc/local-candidate.raucb').stat().st_size if (root/'rauc/local-candidate.raucb').is_file() else None
  finally:subprocess.run(['umount',t],check=True)
 with tempfile.TemporaryDirectory() as t:
  subprocess.run(['mount','-o','ro',loop+'p3',t],check=True)
  try:
   env=dict(l.split('=',1) for l in subprocess.check_output(['grub-editenv',t+'/grub/grubenv','list'],text=True).splitlines());assert env['A_OK']=='1' and env['A_TRY']=='0' and env['ORDER'].split()[0]=='B' and env['B_OK']=='1' and env['B_TRY']=='1';(E/(a+'-cut-grubenv.txt')).write_text('\n'.join(k+'='+v for k,v in env.items())+'\n')
  finally:subprocess.run(['umount',t],check=True)
 (E/(a+'-cut-state.json')).write_text(json.dumps({'result':'verified read-only original-cut state','arch':a,'keyslots':2,'disk_recovery_accepted':True,'matching_private_header_metadata':True,'needs_recovery': 'needs_recovery' in header,'readonly_fsck_exit':p.returncode,'original_mounted_readonly_noload':True,'original_never_repaired_or_booted':True,'identity_shadow_note_unchanged':True,'update_receipt_without_replay':receipt,'receipt_visible_without_replay':receipt is not None,'staging_bytes':staging,'grubenv':env,'unconfirmed_B_trial_consumed':True},indent=2)+'\n');print('ABCUT_ORIGINAL_READONLY_PASS',a,flush=True)
finally:
 if opened:subprocess.run(['cryptsetup','close',mapping],check=True)
 subprocess.run(['losetup','-d',loop],check=True)
