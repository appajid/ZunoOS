#!/usr/bin/env python3
from pathlib import Path
import sys,json,hashlib,struct,zlib,uuid
arch=sys.argv[1];E=Path('evidence/m13-r14');D=Path(f'build/m13-r14-{arch}');p=D/'runtime.img';size=p.stat().st_size;heads=[];tables=[]
with p.open('rb') as f:
 for offset in [512,size-512]:
  f.seek(offset);h=bytearray(f.read(512));assert h[:8]==b'EFI PART';n=struct.unpack_from('<I',h,12)[0];assert n==92;crc=struct.unpack_from('<I',h,16)[0];h[16:20]=b'\0'*4;assert zlib.crc32(h[:n])==crc
  lba,count,length,ec=struct.unpack_from('<QIII',h,72);assert(count,length)==(128,128);f.seek(lba*512);t=f.read(count*length);assert zlib.crc32(t)==ec;heads.append(h);tables.append(t)
assert tables[0]==tables[1] and heads[0][56:72]==heads[1][56:72]
parts=[]
for i in range(128):
 e=tables[0][i*128:(i+1)*128]
 if e[:16]==bytes(16):continue
 first,last=struct.unpack_from('<QQ',e,32);parts.append({'guid':str(uuid.UUID(bytes_le=e[16:32])),'first_lba':first,'last_lba':last})
base=json.loads(Path(f'evidence/m12-k734r2/{arch}-installed-gpt-audit.json').read_text());assert parts==base['partitions'];assert str(uuid.UUID(bytes_le=bytes(heads[0][56:72])))==base['disk_guid'];assert size==base['bytes']
expected=json.loads(Path(f'build/m12-k734r2-{arch}/payload-image-hashes.json').read_text())['v1'];rows={}
with p.open('rb') as f:
 for slot,offset,n in [('A',194*1024**2,expected['bytes']),('B',1218*1024**2,1024**3)]:
  f.seek(offset);h=hashlib.sha256();left=n
  while left:
   b=f.read(min(left,4*1024**2));assert b;h.update(b);left-=len(b)
   if slot=='B':assert not any(b)
  if slot=='A':assert h.hexdigest()==expected['sha256']
  rows[slot]={'bytes_checked':n,'sha256':h.hexdigest()}
# Independently preserve firmware, full root A (including padding), and backup GPT.
def range_sha(path,offset,length):
 h=hashlib.sha256()
 with path.open('rb') as f:
  f.seek(offset)
  while length:
   b=f.read(min(length,4*1024**2));assert b;h.update(b);length-=len(b)
 return h.hexdigest()
source_disk=Path(f'build/m12-k734r2-{arch}/installed.img')
for offset,length in [(0,130*1024**2),(194*1024**2,1024**3),(size-33*512,33*512)]:
 assert range_sha(p,offset,length)==range_sha(source_disk,offset,length),(arch,offset)
env=dict(x.split('=',1) for x in (E/f'{arch}-grubenv.txt').read_text().splitlines() if '=' in x);assert env['A_OK']=='1' and env['A_TRY']=='0';assert env.get('B_OK','0')=='0'
cfg=(E/f'{arch}-grub.cfg').read_text();assert 'm13-initrd.img' in cfg and 'zuno.m13=verify' in cfg
initrd=(E/f'{arch}-initrd-readback.txt').read_text().split()[0];source=Path(f'build/m13-r14-{arch}/m13-initrd.img');assert hashlib.sha256(source.read_bytes()).hexdigest()==initrd
(E/f'{arch}-image-audit.json').write_text(json.dumps({'result':'verified','GPT_and_partition_identities_unchanged':True,'firmware_and_full_root_A_byte_identical_to_M12':True,'root_slots':rows,'grubenv':env,'QA_initrd_sha256':initrd},indent=2)+'\n');print('M13_IMAGE_AUDIT_PASS',arch)
