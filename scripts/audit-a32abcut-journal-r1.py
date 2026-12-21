from pathlib import Path
import subprocess,tempfile,json,os,sys,hashlib
E=Path('evidence/a3.2-abcut-r1');a=sys.argv[1];assert a in ['arm64','amd64'];D=Path('build/a32abcut-r1-'+a);image=D/'journal-view.img';keys=json.loads(Path('config/a24-credentials.local.json').read_text())[a];os.environ['DM_DISABLE_UDEV']='1'
def run(cmd,**kw):return subprocess.run(cmd,check=True,**kw)
loop=subprocess.check_output(['losetup','--find','--show','--partscan',str(image)],text=True).strip();mapping='abcut-journal-'+str(os.getpid());opened=False
try:
 run(['cryptsetup','open','--key-file','-',loop+'p6',mapping],input=keys['recovery'].encode(),capture_output=True);opened=True;run(['dmsetup','mknodes',mapping],stdout=subprocess.DEVNULL);dev='/dev/mapper/'+mapping
 pre=subprocess.check_output(['dumpe2fs','-h',dev],text=True,stderr=subprocess.DEVNULL);before=subprocess.check_output(['dmesg'],text=True).splitlines()
 with tempfile.TemporaryDirectory() as t:
  run(['mount',dev,t])
  try:
   root=Path(t);receipt=(root/'rauc/update-receipt').read_text().split();assert len(receipt)==3 and receipt[1:]==['A','pending'] and len(receipt[0])==32
   src=json.loads(Path('evidence/a3.2-cleanup-r1',a+'-normal-state.json').read_text());assert (root/'identity/machine-id').read_text().strip()==src['machine_id'];assert hashlib.sha256((root/'identity/shadow').read_bytes()).hexdigest()==src['shadow_sha256'];assert (root/'zuno-user/a32-persistence.txt').read_bytes()==b'A32 saved safely'
   staging=(root/'rauc/local-candidate.raucb').stat().st_size;assert staging==(D/'bundles/v2.raucb').stat().st_size
  finally:run(['umount',t])
 after=subprocess.check_output(['dmesg'],text=True).splitlines();delta='\n'.join(after[len(before):])+'\n';(E/(a+'-journal-replay.log')).write_text(delta)
 post=subprocess.check_output(['dumpe2fs','-h',dev],text=True,stderr=subprocess.DEVNULL);assert 'needs_recovery' not in post
 p=subprocess.run(['e2fsck','-fn',dev],capture_output=True,text=True);(E/(a+'-journal-view-fsck.txt')).write_text(p.stdout+p.stderr);assert p.returncode==0
 (E/(a+'-journal-audit.json')).write_text(json.dumps({'result':'verified separate analysis clone journal replay','arch':a,'pre_needs_recovery':'needs_recovery' in pre,'post_needs_recovery':False,'post_fsck_exit':0,'recovery_log_observed':'recovery complete' in delta.lower(),'pending_receipt_after_replay':receipt,'staging_bytes':staging,'identity_shadow_note_unchanged':True,'generic_repair_used':False,'only_analysis_clone_mounted_rw':True,'analysis_clone_not_boot_qualified':True},indent=2)+'\n');print('ABCUT_JOURNAL_ANALYSIS_PASS',a,flush=True)
finally:
 if opened:run(['cryptsetup','close',mapping])
 run(['losetup','-d',loop])
