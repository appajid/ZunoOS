from pathlib import Path
import json,hashlib,struct,zlib,uuid
E=Path('evidence/a3.2-ab-r1');rows={}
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
 d=Path('build/a32ab-r1-'+a);payload=json.loads((E/(a+'-payloads.json')).read_text())['roots'];source=json.loads(Path('evidence/a3.2-cleanup-r1/image-identity.json').read_text())['cases'][a+'-normal'];control=None
 for case in ['control','update','badhealth']:
  p=d/(case+'.img');m=gpt(p);assert m['disk_id']==source['disk_id'] and m['partition_ids']==source['partition_ids'] and m['geometry']==source['geometry'];A,B=m['geometry'][3:5];ao=A[0]*512;bo=B[0]*512;alen=(A[1]-A[0]+1)*512;blen=(B[1]-B[0]+1)*512
  assert digest(p,ao,payload['v1']['bytes'])==payload['v1']['sha256'];afull=digest(p,ao,alen)
  bfull=digest(p,bo,blen)
  if control is None:control={'A':afull,'B':bfull}
  assert afull==control['A']
  expected=None if case=='control' else 'v2' if case=='update' else 'badhealth'
  if expected:assert digest(p,bo,payload[expected]['bytes'])==payload[expected]['sha256']
  if expected:assert bfull!=control['B']
  m.update({'result':'verified','A_full_slot_sha256':afull,'B_full_slot_sha256':bfull,'A_matches_control_entire_slot':True,'B_expected_payload':expected or 'retained unmodified source slot; not boot qualified','B_payload_sha256':payload[expected]['sha256'] if expected else None,'image':str(p.resolve()),'bytes':p.stat().st_size});rows[a+'-'+case]=m
(E/'image-identity.json').write_text(json.dumps({'result':'verified','cases':rows,'slot_A_unchanged_through_updates':True,'GPT_identity_preserved':True},indent=2)+'\n');print('AB_SLOT_GPT_PASS')
