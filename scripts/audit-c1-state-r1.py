from pathlib import Path
import subprocess,tempfile,json,hashlib,os,stat,sys
E=Path('evidence/c1-r1');a=sys.argv[1];case=sys.argv[2];assert case in ['normal','trust'];D=Path('build/c1-r2-'+a);credentials=json.loads(Path('config/c1-credentials.local.json').read_text())[a];image=D/(case+'.img');mapping='zuno-a24-audit-'+str(os.getpid());os.environ['DM_DISABLE_UDEV']='1'
def run(args,**kw):return subprocess.run(args,check=True,**kw)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
loop=subprocess.check_output(['losetup','--find','--show','--read-only','--partscan',str(image)],text=True).strip();opened=False
try:
 part=loop+'p6';meta=json.loads(subprocess.check_output(['cryptsetup','luksDump','--dump-json-metadata',part],text=True));assert len(meta['keyslots'])==2
 backup=D/'normal.luks-header';assert stat.S_IMODE(backup.stat().st_mode)==0o600
 header_meta=json.loads(subprocess.check_output(['cryptsetup','luksDump','--dump-json-metadata',str(backup)],text=True));assert header_meta==meta
 assert subprocess.check_output(['cryptsetup','luksUUID',str(backup)],text=True)==subprocess.check_output(['cryptsetup','luksUUID',part],text=True)
 checks={}
 for name,value in credentials.items():
  if name=='login':continue
  p=subprocess.run(['cryptsetup','open','--test-passphrase','--key-file','-',part],input=value.encode(),capture_output=True);assert p.returncode==0;checks[name]=True
 for name,value in [('old_disk','M12UserUnlockPassword'),('old_recovery','M12RecoveryFixtureOnly256bits-0123456789abcdef0123456789abcdef')]:
  p=subprocess.run(['cryptsetup','open','--test-passphrase','--key-file','-',part],input=value.encode(),capture_output=True);assert p.returncode!=0;checks[name+'_refused']=True
 run(['cryptsetup','open','--readonly','--key-file','-',part,mapping],input=credentials['recovery'].encode(),capture_output=True);opened=True;run(['dmsetup','mknodes',mapping],stdout=subprocess.DEVNULL)
 p=subprocess.run(['e2fsck','-fn','/dev/mapper/'+mapping],text=True,capture_output=True);(E/(a+'-'+case+'-fsck.txt')).write_text(p.stdout+p.stderr);assert p.returncode==0
 with tempfile.TemporaryDirectory() as t:
  run(['mount','-o','ro,noload','/dev/mapper/'+mapping,t]);root=Path(t)
  try:
   assert (root/'user/persistence-token').read_bytes()==b'ZUNO_M9_PERSISTENT_DATA_V1\n' and (root/'schema').read_bytes()==b'1\n'
   identity=root/'identity';mid=(identity/'machine-id').read_text().strip();assert len(mid)==32
   assert (root/'installation-complete').read_text()==f'zunoos-m12\narch={a}\nmachine-id={mid}\n'
   accounts={l.split(':')[0]:l.split(':')[1] for l in (identity/'shadow').read_text().splitlines()};assert accounts['root'].startswith(('!','*')) and accounts['zuno'].startswith('$')
   assert stat.S_IMODE((identity/'shadow').stat().st_mode)==0o600 and (identity/'shadow').stat().st_uid==0
   assert not any((root/p).exists() for p in ['initial-shadow','initial-passwd','etc'])
   user=root/'zuno-user';app=root/'zuno-app';assert user.stat().st_uid==996 and stat.S_IMODE(user.stat().st_mode)==0o700
   def tree(base):
    out={}
    for p in sorted(base.rglob('*')):
     assert not p.is_symlink();st=p.stat();out[str(p.relative_to(base))]={'uid':st.st_uid,'gid':st.st_gid,'mode':stat.S_IMODE(st.st_mode),'sha256':sha(p) if p.is_file() else None}
     if p.is_file():assert all(v.encode() not in p.read_bytes() for v in credentials.values())
    return out
   users=tree(user);apps=tree(app);counter=int((app/'state').read_text()) if (app/'state').exists() else 0
   if True:
    if case=='trust':
     base=json.loads((E/(a+'-normal-state.json')).read_text());assert mid==base['machine_id'] and sha(identity/'shadow')==base['shadow_sha256']
    else:
     old=json.loads(Path('evidence/a3.2-cleanup-r1',a+'-normal-state.json').read_text());assert mid!=old['machine_id'] and sha(identity/'shadow')!=old['shadow_sha256']
    assert set(users)=={'a32-persistence.txt','.recent-files'},users.keys()
    assert (user/'a32-persistence.txt').read_bytes()==b'A32 saved safely'
    name=b'a32-persistence.txt';assert (user/'.recent-files').read_bytes()==b'ZREC1'+bytes([1])+len(name).to_bytes(2,'little')+name
    assert not apps and counter==0
    for p in [user/'a32-persistence.txt',user/'.recent-files']:assert p.stat().st_uid==996 and p.stat().st_gid==988 and stat.S_IMODE(p.stat().st_mode)==0o600
   out={'result':'verified','arch':a,'case':case,'machine_id':mid,'shadow_sha256':sha(identity/'shadow'),'user_tree':users,'app_tree':apps,'app_open_counter':counter,'credentials':checks,'LUKS_keyslots':len(meta['keyslots']),'LUKS_uuid':subprocess.check_output(['cryptsetup','luksUUID',part],text=True).strip(),'root_locked':True,'seed_credentials_absent':True,'secrets_absent_from_user_app_data':True,'read_only':True,'matching_private_header_metadata':True,'source_machine_id_unchanged':True,'source_shadow_hash_unchanged':True,'internal_completion_marker_matches_identity':True,'filesystem_clean_after_recovery':True}
   if case=='trust':
    receipt=(root/'rauc/update-receipt').read_text().split();assert len(receipt)==3 and receipt[1:]==['B','ready'] and len(receipt[0])==32
    assert receipt[0]!=json.loads((E/(a+'-QA-prepared.json')).read_text())['synthetic_stale_ready_request'];out['update_receipt']=receipt
   else:
    assert not (root/'rauc/update-receipt').exists(),'fresh ordinary image must not inherit an update receipt'
    out['update_receipt']=None
   assert not (root/'rauc/local-candidate.raucb').exists();out['staging_file_absent_after_recovery']=True
   (E/(a+'-'+case+'-state.json')).write_text(json.dumps(out,indent=2)+'\n')
  finally:run(['umount',t])
 with tempfile.TemporaryDirectory() as t:
  run(['mount','-o','ro',loop+'p3',t])
  try:(E/(a+'-'+case+'-grubenv.txt')).write_text(subprocess.check_output(['grub-editenv',t+'/grub/grubenv','list'],text=True))
  finally:run(['umount',t])
 (E/(a+'-'+case+'-gpt.json')).write_text(subprocess.check_output(['sfdisk','--json',loop],text=True))
 print('A32_STOPPED_STATE_PASS',a,case,flush=True)
finally:
 if opened:run(['cryptsetup','close',mapping])
 run(['losetup','-d',loop])
