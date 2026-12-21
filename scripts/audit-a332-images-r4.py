from pathlib import Path
import json,hashlib,struct,zlib,uuid,time
E=Path('evidence/a3.3.2-r1');rows={}
def digest(p,offset,length):
 with p.open('rb') as f:
  f.seek(offset);h=hashlib.sha256()
  while length:b=f.read(min(length,1048576));assert b;length-=len(b);h.update(b)
 return h.hexdigest()
def gpt(p):
 size=p.stat().st_size
 with p.open('rb') as f:
  f.seek(512);h=f.read(512);assert h[:8]==b'EFI PART';n=struct.unpack_from('<I',h,12)[0];v=bytearray(h[:n]);v[16:20]=bytes(4);assert zlib.crc32(v)==struct.unpack_from('<I',h,16)[0]
  count,width=struct.unpack_from('<II',h,80);f.seek(struct.unpack_from('<Q',h,72)[0]*512);ents=f.read(count*width);assert zlib.crc32(ents)==struct.unpack_from('<I',h,88)[0];geom=[];ids=[]
  for i in range(count):
   e=ents[i*width:(i+1)*width]
   if e[:16]!=bytes(16):geom.append(list(struct.unpack_from('<QQ',e,32)));ids.append(str(uuid.UUID(bytes_le=e[16:32])))
  assert len(geom)==6
  f.seek(size-512);b=f.read(512);assert b[:8]==b'EFI PART' and b[56:72]==h[56:72];v=bytearray(b[:n]);v[16:20]=bytes(4);assert zlib.crc32(v)==struct.unpack_from('<I',b,16)[0];f.seek(struct.unpack_from('<Q',b,72)[0]*512);assert f.read(count*width)==ents
 return {'disk_id':str(uuid.UUID(bytes_le=h[56:72])),'partition_ids':ids,'geometry':geom,'GPT_primary_backup_CRC':True}
for a in ['arm64','amd64']:
 end=time.monotonic()+3600
 while not (E/(a+'-trust-r4-runtime.json')).exists():
  assert time.monotonic()<end;time.sleep(1)
 d=Path('build/a332-r1-'+a);source=Path('build/a32abrollback-r2-'+a)/'resume.img';m0=gpt(source);A,B=m0['geometry'][3:5];ao=A[0]*512;bo=B[0]*512;alen=(A[1]-A[0]+1)*512;blen=(B[1]-B[0]+1)*512
 qa=d/'root-qa-r3.squashfs';expected=hashlib.sha256()
 with qa.open('rb') as f:
  while b:=f.read(1048576):expected.update(b)
 with source.open('rb') as f:
  f.seek(ao+qa.stat().st_size);left=alen-qa.stat().st_size
  while left:b=f.read(min(left,1048576));assert b;left-=len(b);expected.update(b)
 p=d/'trust.img';p.chmod(0o444);assert gpt(p)==m0;ah=digest(p,ao,alen);bh=digest(p,bo,blen);assert ah==expected.hexdigest();assert bh==digest(source,bo,blen)
 source_expected=json.loads((E/(a+'-input-identity-r3.json')).read_text())['source_sha256'];assert digest(source,0,source.stat().st_size)==source_expected
 rows[a]={'result':'verified','GPT':m0,'A_full_slot_sha256':ah,'B_full_slot_sha256':bh,'A_matches_QA_prefix_and_original_tail':True,'B_entire_slot_unchanged':True,'source_image_unchanged':True,'runtime_sha256':digest(p,0,p.stat().st_size),'bytes':p.stat().st_size}
 print('A332_ARCH_IMAGE_AUDIT_PASS',a,flush=True)
(E/'image-identity.json').write_text(json.dumps({'result':'verified','architectures':rows},indent=2)+'\n');print('A332_IMAGE_IDENTITY_PASS')
