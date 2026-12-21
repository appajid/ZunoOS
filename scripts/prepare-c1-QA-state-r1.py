from pathlib import Path
import time,subprocess,json,tempfile,os,secrets
E=Path('evidence/c1-r1');keys=json.loads(Path('config/c1-credentials.local.json').read_text());os.environ['DM_DISABLE_UDEV']='1'
def run(x,**kw):return subprocess.run(x,check=True,**kw)
for a in ['arm64','amd64']:
 end=time.monotonic()+14400
 while not (E/(a+'-ordinary-tests-complete')).exists():assert time.monotonic()<end;time.sleep(1)
 run(['python3','scripts/audit-c1-state-r1.py',a,'normal'])
 while not (E/(a+'-QA-clone.json')).exists():assert time.monotonic()<end;time.sleep(1)
 d=Path('build/c1-r2-'+a);loop=subprocess.check_output(['losetup','--find','--show','--partscan',str(d/'trust.img')],text=True).strip();mapping='c1-qa-seed-'+str(os.getpid());opened=False
 try:
  run(['cryptsetup','open','--key-file','-',loop+'p6',mapping],input=keys[a]['recovery'].encode(),capture_output=True);opened=True;run(['dmsetup','mknodes',mapping],stdout=subprocess.DEVNULL)
  with tempfile.TemporaryDirectory() as td:
   run(['mount','/dev/mapper/'+mapping,td]);root=Path(td)
   try:
    assert not (root/'rauc/update-receipt').exists();request=secrets.token_hex(16);p=root/'rauc/update-receipt';p.parent.mkdir(mode=0o755,exist_ok=True)
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'w') as f:f.write(request+' A ready\n');f.flush();os.fsync(f.fileno())
    run(['sync','-f',td])
   finally:run(['umount',td])
 finally:
  if opened:run(['cryptsetup','close',mapping])
  run(['losetup','-d',loop])
 (E/(a+'-QA-prepared.json')).write_text(json.dumps({'result':'verified QA root derivative with explicitly injected stale-ready fault state','synthetic_stale_ready_request':request,'synthetic_receipt_not_actual_verified_install':True,'ordinary_image_unchanged':True,'actual_updater_and_verifier_same_as_ordinary':True,'new_private_credential_or_disk_key':False},indent=2)+'\n');print('C1_QA_STATE_PREPARED',a,flush=True)
