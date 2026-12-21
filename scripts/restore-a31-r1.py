"""Engineering recovery recipe: ONLY new A3.1 regular-image copies, never devices."""
from pathlib import Path
import subprocess,json,hashlib,os,stat,uuid,struct,zlib
E=Path('evidence/a3.1-r1')
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def restore_checked(image,backup,m):
 # Refusal precedes any writable image open. The manifest is a locally trusted
 # engineering binding; it is not a production signature/secure-boot authority.
 if sha(backup)!=m['backup_sha256'] or backup.stat().st_size!=m['backup_bytes']:raise ValueError('backup digest/size does not match trusted installation binding')
 if subprocess.check_output(['cryptsetup','luksUUID',str(backup)],text=True).strip()!=m['LUKS_uuid']:raise ValueError('backup UUID mismatch')
 image=image.absolute();s=image.lstat()
 if not stat.S_ISREG(s.st_mode) or s.st_nlink!=1 or image.name!='recovered.img' or image.parent.name!='a31-r1-'+m['arch'] or image.resolve()==Path(m['source']).resolve() or not s.st_mode&0o200 or s.st_size!=m['source_bytes']:raise ValueError('only a separate writable A3.1 recovery copy is supported')
 fd=os.open(image,os.O_RDWR|os.O_NOFOLLOW|os.O_CLOEXEC);loop=None
 try:
  held=os.fstat(fd);assert held.st_ino==s.st_ino and held.st_dev==s.st_dev
  os.lseek(fd,512+56,0);guid=str(uuid.UUID(bytes_le=os.read(fd,16)))
  if guid!=m['disk_guid']:raise ValueError('target installation GUID mismatch')
  header=os.pread(fd,512,512);table=os.pread(fd,16384,1024)
  if header[:8]!=b'EFI PART' or struct.unpack_from('<II',header,80)!=(128,128):raise ValueError('unsupported GPT')
  checked=bytearray(header[:92]);crc=struct.unpack_from('<I',checked,16)[0];checked[16:20]=bytes(4)
  if zlib.crc32(checked)!=crc or zlib.crc32(table)!=struct.unpack_from('<I',header,88)[0]:raise ValueError('GPT checksum mismatch')
  start,end=struct.unpack_from('<QQ',table[5*128:6*128],32)
  if start*512!=m['state_offset'] or (end-start+1)*512!=m['state_bytes']:raise ValueError('encrypted-state geometry mismatch')
  loop=subprocess.check_output(['losetup','--find','--show','--partscan',f'/proc/{os.getpid()}/fd/{fd}'],text=True).strip()
  subprocess.run(['cryptsetup','luksHeaderRestore','--batch-mode','--header-backup-file',str(backup),loop+'p6'],check=True,capture_output=True)
  assert subprocess.check_output(['cryptsetup','luksUUID',loop+'p6'],text=True).strip()==m['LUKS_uuid'];os.fsync(fd)
  after=image.lstat();assert after.st_ino==s.st_ino and after.st_dev==s.st_dev
 finally:
  if loop:subprocess.run(['losetup','-d',loop],check=True)
  os.close(fd)
if __name__=='__main__':
 for a in ['arm64','amd64']:
  m=json.loads((E/(a+'-recovery-manifest.json')).read_text());image=Path('build/a31-r1-'+a+'/recovered.img').resolve();backup=Path(m['backup']);other=Path(json.loads((E/(('amd64' if a=='arm64' else 'arm64')+'-recovery-manifest.json')).read_text())['backup'])
  with image.open('rb') as f:f.seek(m['state_offset']);before=hashlib.sha256(f.read(m['backup_bytes'])).hexdigest()
  try:restore_checked(image,other,m)
  except ValueError:pass
  else:raise AssertionError('wrong-install backup was not refused')
  with image.open('rb') as f:f.seek(m['state_offset']);assert hashlib.sha256(f.read(m['backup_bytes'])).hexdigest()==before
  restore_checked(image,backup,m)
  (E/(a+'-header-restoration.json')).write_text(json.dumps({'result':'verified header restore on separate copy','target':str(image),'backup_sha256':m['backup_sha256'],'backup_uuid':m['LUKS_uuid'],'wrong_install_backup_refused_before_write':True,'wrong_backup_header_unchanged':True,'binding':'trusted local manifest; not a production signature'},indent=2)+'\n');print('A31_HEADER_RESTORED',a,flush=True)
 assert not subprocess.check_output(['losetup','-a'],text=True).strip()
 subprocess.run(['sync'],check=True);subprocess.run(['mount','-o','remount,ro','/'],check=True)
 (E/'compiler-restoration-clean.json').write_text(json.dumps({'loops_detached':True,'root_readonly':True})+'\n');subprocess.run(['sync'],check=True);subprocess.run(['poweroff','-f'],check=True)
