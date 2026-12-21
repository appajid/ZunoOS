from pathlib import Path
import subprocess,json,os,sys
E=Path('evidence/a3.2-r2');a=sys.argv[1];D=Path('build/a32-r2-'+a);keys=json.loads(Path('config/a24-credentials.local.json').read_text())[a];os.environ['DM_DISABLE_UDEV']='1';rows=[]
for checkpoint in ['before-format','before-recovery-key','before-publication']:
 image=D/('snapshot-'+checkpoint+'.partial');loop=subprocess.check_output(['losetup','--find','--show','--read-only','--partscan',str(image)],text=True).strip();mapping='a32-check-'+str(os.getpid());opened=False
 try:
  part=loop+'p6';is_luks=subprocess.run(['cryptsetup','isLuks',part],capture_output=True).returncode==0
  assert not (D/'interrupted.img').exists()
  row={'checkpoint':checkpoint,'read_only':True,'final_name_absent':True,'is_LUKS':is_luks}
  if checkpoint=='before-format':
   assert not is_luks
   probe=subprocess.run(['blkid','-p','-s','TYPE','-o','value',part],text=True,capture_output=True);assert probe.returncode in [0,2] and not probe.stdout.strip();row['no_recognized_state_filesystem']=True
  else:
   assert is_luks;meta=json.loads(subprocess.check_output(['cryptsetup','luksDump','--dump-json-metadata',part],text=True));assert len(meta['keyslots'])==(1 if checkpoint=='before-recovery-key' else 2);row['keyslots']=len(meta['keyslots'])
   for name in ['disk','recovery']:
    p=subprocess.run(['cryptsetup','open','--test-passphrase','--key-file','-',part],input=keys[name].encode(),capture_output=True);expected=name=='disk' or checkpoint=='before-publication';assert (p.returncode==0)==expected;row[name+'_accepted']=p.returncode==0
   subprocess.run(['cryptsetup','open','--readonly','--key-file','-',part,mapping],input=keys['disk'].encode(),capture_output=True,check=True);opened=True;subprocess.run(['dmsetup','mknodes',mapping],check=True,stdout=subprocess.DEVNULL)
   if checkpoint=='before-recovery-key':
    probe=subprocess.run(['blkid','-p','-s','TYPE','-o','value','/dev/mapper/'+mapping],capture_output=True);assert probe.returncode in [0,2] and not probe.stdout.strip();row['no_recognized_decrypted_filesystem']=True
   else:
    p=subprocess.run(['e2fsck','-fn','/dev/mapper/'+mapping],text=True,capture_output=True);(E/(a+'-late-partial-fsck.txt')).write_text(p.stdout+p.stderr);assert p.returncode==0;row['clean_decrypted_ext4']=True
  rows.append(row)
 finally:
  if opened:subprocess.run(['cryptsetup','close',mapping],check=True)
  subprocess.run(['losetup','-d',loop],check=True)
(E/(a+'-checkpoint-state.json')).write_text(json.dumps({'result':'verified','arch':a,'cases':rows,'scope':'First two paused snapshots; late checkpoint followed by QEMU stop. Late partial can be internally complete and must not be force-booted.'},indent=2)+'\n');print('A32_CHECKPOINT_STATE_PASS',a,flush=True)
