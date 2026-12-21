from pathlib import Path
import json,hashlib,struct,zlib,uuid
E=Path('evidence/a3.2-abcut-r1');rows={}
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
 d=Path('build/a32abcut-r1-'+a);payload=json.loads((E/(a+'-payloads.json')).read_text());source=Path('build/a32ab-r1-'+a)/'control.img';m0=gpt(source);A,B=m0['geometry'][3:5];ao=A[0]*512;bo=B[0]*512;alen=(A[1]-A[0]+1)*512;blen=(B[1]-B[0]+1)*512
 qa=d/'root-v1.squashfs';expectedA=hashlib.sha256()
 with qa.open('rb') as f:
  while b:=f.read(1048576):expectedA.update(b)
 with source.open('rb') as f:
  f.seek(ao+qa.stat().st_size);left=alen-qa.stat().st_size
  while left:b=f.read(min(left,1048576));assert b;left-=len(b);expectedA.update(b)
 good=Path('build/a32ab-r1-'+a)/'root-v2.squashfs';assert digest(good,0,good.stat().st_size)==payload['v2']['sha256'];prefix=digest(good,0,16*1024**2);cutB=None
 for case in ['cut','journal-view','resume']:
  p=d/(case+'.img');m=gpt(p);assert m==m0
  afull=digest(p,ao,alen);assert afull==expectedA.hexdigest();bfull=digest(p,bo,blen);actualprefix=digest(p,bo,16*1024**2);assert actualprefix==prefix
  bpayload=digest(p,bo,payload['v2']['bytes'])
  if case in ['cut','journal-view']:assert bpayload!=payload['v2']['sha256']
  else:assert bpayload==payload['v2']['sha256']
  if case=='cut':cutB=bfull
  elif case=='journal-view':assert bfull==cutB
  else:assert bfull!=cutB
  row=dict(m);row.update({'result':'verified','A_full_slot_sha256':afull,'A_matches_prepared_input_entire_slot':True,'B_full_slot_sha256':bfull,'B_16MiB_sha256':actualprefix,'B_prefix_matches_signed_v2':True,'B_payload_sha256':bpayload,'B_payload_complete':case=='resume','image':str(p.resolve()),'bytes':p.stat().st_size});rows[a+'-'+case]=row
(E/'image-identity.json').write_text(json.dumps({'result':'verified','cases':rows,'slot_A_unchanged':True,'partial_B_proven_on_original':True,'journal_view_slots_unchanged':True,'GPT_identity_preserved':True},indent=2)+'\n');print('ABCUT_SLOT_GPT_PASS')
