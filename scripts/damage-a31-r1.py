from pathlib import Path
import subprocess,json,hashlib,os
E=Path('evidence/a3.1-r1')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
for a in ['arm64','amd64']:
 m=json.loads((E/(a+'-recovery-manifest.json')).read_text());source=Path(m['source']);backup=Path(m['backup']);assert sha(backup)==m['backup_sha256']
 loop=subprocess.check_output(['losetup','--find','--show','--read-only','--partscan',str(source)],text=True).strip()
 try:
  v=json.loads(subprocess.check_output(['cryptsetup','luksDump','--dump-json-metadata',loop+'p6'],text=True));segment=v['segments']['0'];assert int(segment['offset'])==m['backup_bytes'];assert subprocess.check_output(['cryptsetup','luksUUID',loop+'p6'],text=True).strip()==m['LUKS_uuid'];assert subprocess.check_output(['cryptsetup','luksUUID',str(backup)],text=True).strip()==m['LUKS_uuid']
 finally:subprocess.run(['losetup','-d',loop],check=True)
 target=Path('build/a31-r1-'+a+'/damaged.img');assert target.resolve()!=source.resolve() and target.stat().st_size==source.stat().st_size
 with target.open('r+b') as f:
  f.seek(m['state_offset']);f.write(bytes(m['backup_bytes']));f.flush();os.fsync(f.fileno());f.seek(m['state_offset']);assert f.read(m['backup_bytes'])==bytes(m['backup_bytes'])
 loop=subprocess.check_output(['losetup','--find','--show','--read-only','--partscan',str(target)],text=True).strip()
 try:assert subprocess.run(['cryptsetup','isLuks',loop+'p6'],capture_output=True).returncode!=0
 finally:subprocess.run(['losetup','-d',loop],check=True)
 (E/(a+'-fault-injection.json')).write_text(json.dumps({'result':'verified deliberate complete header/keyslot loss on disposable copy','target':str(target.resolve()),'bytes_zeroed':m['backup_bytes'],'offset':m['state_offset'],'segment_offset_and_backup_size_match':True,'header_backup_uuid_matches_source':True,'isLuks_refused':True},indent=2)+'\n');print('A31_HEADER_LOSS_INJECTED',a,flush=True)
assert not subprocess.check_output(['losetup','-a'],text=True).strip()
subprocess.run(['sync'],check=True);subprocess.run(['mount','-o','remount,ro','/'],check=True)
(E/'compiler-fault-preparation-clean.json').write_text(json.dumps({'loops_detached':True,'root_readonly':True})+'\n')
subprocess.run(['sync'],check=True);subprocess.run(['poweroff','-f'],check=True)
