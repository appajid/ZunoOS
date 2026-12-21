from pathlib import Path
import json,subprocess,tempfile,hashlib,sys,os,stat,ctypes
E=Path('evidence/a3.2-crypt-r1');a=sys.argv[1];case=sys.argv[2];assert a in ['arm64','amd64'] and case in ['keyfail','headerfail'];d=Path('build/a32crypt-r1-'+a);keys=json.loads(Path('config/a24-credentials.local.json').read_text())[a];os.environ['DM_DISABLE_UDEV']='1'
p=d/(case+'.img.partial');assert not (d/(case+'.img')).exists() and not (d/(case+'.luks-header')).exists();assert stat.S_IMODE(p.stat().st_mode) in [0o600,0o400]
loop=subprocess.check_output(['losetup','--find','--show','--read-only','--partscan',str(p)],text=True).strip();mapping='cryptfail-audit-'+str(os.getpid());opened=False
try:
 part=loop+'p6';meta=json.loads(subprocess.check_output(['cryptsetup','luksDump','--dump-json-metadata',part],text=True));count=1 if case=='keyfail' else 2;assert len(meta['keyslots'])==count
 checks={}
 for name in ['disk','recovery']:
  r=subprocess.run(['cryptsetup','open','--test-passphrase','--key-file','-',part],input=keys[name].encode(),capture_output=True);expected=name=='disk' or case=='headerfail';assert (r.returncode==0)==expected;checks[name+'_accepted']=expected
 subprocess.run(['cryptsetup','open','--readonly','--key-file','-',part,mapping],input=keys['disk'].encode(),capture_output=True,check=True);opened=True;subprocess.run(['dmsetup','mknodes',mapping],check=True,stdout=subprocess.DEVNULL)
 out={'result':'verified','arch':a,'case':case,'read_only':True,'keyslots':count,'keys':checks,'final_header_absent':True}
 if case=='keyfail':
  r=subprocess.run(['blkid','-p','-s','TYPE','-o','value','/dev/mapper/'+mapping],capture_output=True);assert r.returncode in [0,2] and not r.stdout.strip();out['unformatted_state']=True
 else:
  r=subprocess.run(['e2fsck','-fn','/dev/mapper/'+mapping],text=True,capture_output=True);(E/(a+'-'+case+'-fsck.txt')).write_text(r.stdout+r.stderr);assert r.returncode==0
  with tempfile.TemporaryDirectory() as t:
   subprocess.run(['mount','-o','ro,noload','/dev/mapper/'+mapping,t],check=True)
   try:
    root=Path(t);assert not (root/'installation-complete').exists()
    assert not any((root/n).exists() for n in ['initial-shadow','initial-passwd','etc'])
    identity=root/'identity';accounts=dict(line.split(':')[:2] for line in (identity/'shadow').read_text().splitlines());assert accounts['root'].startswith(('!','*')) and accounts['zuno'].startswith('$')
    assert stat.S_IMODE((identity/'shadow').stat().st_mode)==0o600
    lib=ctypes.CDLL('libcrypt.so.1');lib.crypt.argtypes=[ctypes.c_char_p,ctypes.c_char_p];lib.crypt.restype=ctypes.c_char_p
    assert lib.crypt(keys['login'].encode(),accounts['zuno'].encode())==accounts['zuno'].encode()
    assert lib.crypt(b'M12LoginPassword42',accounts['zuno'].encode())!=accounts['zuno'].encode()
    out['new_login_hash_verified']=True
    assert len((identity/'machine-id').read_text().strip())==32
    assert not list((root/'zuno-user').iterdir()) and not list((root/'zuno-app').iterdir())
    out.update({'clean_ext4':True,'installation_complete_absent':True,'root_locked':True,'seed_credentials_absent':True,'user_app_empty':True,'identity_present':True})
   finally:subprocess.run(['umount',t],check=True)
 (E/(a+'-'+case+'-state.json')).write_text(json.dumps(out,indent=2)+'\n')
finally:
 if opened:subprocess.run(['cryptsetup','close',mapping],check=True)
 subprocess.run(['losetup','-d',loop],check=True)
print('CRYPT_FAILURE_AUDIT_PASS',a,case,flush=True)
