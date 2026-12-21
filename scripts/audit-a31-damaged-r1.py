from pathlib import Path
import subprocess,json,tempfile,sys,os
E=Path('evidence/a3.1-r1');a=sys.argv[1];assert a in ['arm64','amd64'];image=Path('build/a31-r1-'+a+'/damaged.img');credentials=json.loads(Path('config/a24-credentials.local.json').read_text())[a]
loop=subprocess.check_output(['losetup','--find','--show','--read-only','--partscan',str(image)],text=True).strip()
try:
 assert subprocess.run(['cryptsetup','isLuks',loop+'p6'],capture_output=True).returncode!=0
 for key in ['disk','recovery']:
  p=subprocess.run(['cryptsetup','open','--test-passphrase','--key-file','-',loop+'p6'],input=credentials[key].encode(),capture_output=True);assert p.returncode!=0
 p=subprocess.run(['e2fsck','-fn',loop+'p3'],capture_output=True,text=True);(E/(a+'-damaged-boot-fsck.txt')).write_text(p.stdout+p.stderr);assert p.returncode==0
 with tempfile.TemporaryDirectory() as t:
  subprocess.run(['mount','-o','ro',loop+'p3',t],check=True)
  try:(E/(a+'-damaged-grubenv.txt')).write_text(subprocess.check_output(['grub-editenv',t+'/grub/grubenv','list'],text=True))
  finally:subprocess.run(['umount',t],check=True)
 (E/(a+'-damaged-state.json')).write_text(json.dumps({'result':'verified deliberate unavailable encrypted state','both_intended_keys_cannot_open_headerless_volume':True,'isLuks_refused':True,'boot_fsck_exit':0,'read_only':True})+'\n');print('A31_DAMAGED_STATE_REFUSES',a)
finally:subprocess.run(['losetup','-d',loop],check=True)
