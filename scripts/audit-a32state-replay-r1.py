from pathlib import Path
import subprocess,tempfile,json,hashlib,os,sys,stat
E=Path('evidence/a3.2-statecut-r1');a=sys.argv[1];assert a in ['arm64','amd64'];d=Path('build/a32state-r1-'+a);keys=json.loads(Path('config/a24-credentials.local.json').read_text())[a];os.environ['DM_DISABLE_UDEV']='1'
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
original=d/'interrupted.img.partial';copy=d/'state-replay.img';assert stat.S_IMODE(original.stat().st_mode) in [0o600,0o400] and original.stat().st_size==2756*1024*1024;expected=json.loads((E/(a+'-cut-runtime.json')).read_text())['partial_sha256'];assert sha(original)==expected and sha(copy)==expected
assert not (d/'interrupted.img').exists() and not (d/'interrupted.luks-header').exists()
rows={}
for label,image,writable in [('original',original,False),('analysis',copy,True)]:
 args=['losetup','--find','--show','--partscan']+([] if writable else ['--read-only'])+[str(image)];loop=subprocess.check_output(args,text=True).strip();mapping='statecut-audit-'+str(os.getpid());opened=False
 try:
  part=loop+'p6';meta=json.loads(subprocess.check_output(['cryptsetup','luksDump','--dump-json-metadata',part],text=True));assert len(meta['keyslots'])==2
  for name in ['disk','recovery']:
   p=subprocess.run(['cryptsetup','open','--test-passphrase','--key-file','-',part],input=keys[name].encode(),capture_output=True);assert p.returncode==0
  subprocess.run(['cryptsetup','open']+([] if writable else ['--readonly'])+['--key-file','-',part,mapping],input=keys['disk'].encode(),capture_output=True,check=True);opened=True;subprocess.run(['dmsetup','mknodes',mapping],check=True,stdout=subprocess.DEVNULL)
  device='/dev/mapper/'+mapping
  header=subprocess.check_output(['dumpe2fs','-h',device],text=True,stderr=subprocess.DEVNULL);(E/(a+'-'+label+'-filesystem.txt')).write_text(header)
  check=subprocess.run(['e2fsck','-fn',device],text=True,capture_output=True);(E/(a+'-'+label+'-pre-fsck.txt')).write_text(check.stdout+check.stderr);assert check.returncode in [0,4],check.returncode
  row={'two_keyslots':True,'disk_recovery_accepted':True,'pre_needs_recovery':'needs_recovery' in header,'pre_readonly_fsck_exit':check.returncode,'original_readonly':not writable}
  if writable:
   before=subprocess.check_output(['dmesg'],text=True).splitlines()
   with tempfile.TemporaryDirectory() as t:
    subprocess.run(['mount',device,t],check=True)
    try:
     root=Path(t);assert not (root/'installation-complete').exists()
     row.update({'completion_marker_absent':True,'identity_present':(root/'identity').is_dir(),'temporary_accounts_present':(root/'etc').is_dir(),'seed_account_files_present':any((root/n).exists() for n in ['initial-shadow','initial-passwd'])})
    finally:subprocess.run(['umount',t],check=True)
   after=subprocess.check_output(['dmesg'],text=True).splitlines();delta='\n'.join(after[len(before):])+'\n';(E/(a+'-journal-mount.log')).write_text(delta)
   final=subprocess.check_output(['dumpe2fs','-h',device],text=True,stderr=subprocess.DEVNULL);assert 'needs_recovery' not in final
   p=subprocess.run(['e2fsck','-fn',device],text=True,capture_output=True);(E/(a+'-analysis-post-fsck.txt')).write_text(p.stdout+p.stderr);assert p.returncode==0
   row.update({'normal_mount_unmount_succeeded':True,'post_fsck_exit':0,'post_needs_recovery':False,'explicit_repair_commands_used':False,'journal_recovery_log_observed':'recovery complete' in delta.lower()})
  rows[label]=row
 finally:
  if opened:subprocess.run(['cryptsetup','close',mapping],check=True)
  subprocess.run(['losetup','-d',loop],check=True)
assert sha(original)==expected
(E/(a+'-replay-audit.json')).write_text(json.dumps({'result':'verified','arch':a,'cases':rows,'original_sha256':expected,'original_unchanged':True,'analysis_clone_only_modified':True,'analysis_not_boot_qualified':True},indent=2)+'\n');print('STATE_REPLAY_AUDIT_PASS',a,flush=True)
