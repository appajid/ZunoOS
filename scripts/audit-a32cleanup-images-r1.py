from pathlib import Path
import hashlib,json,struct,zlib,uuid
E=Path('evidence/a3.2-cleanup-r1');out={}
def metadata(p):
 size=p.stat().st_size
 with p.open('rb') as f:
  f.seek(512);h=f.read(512);assert h[:8]==b'EFI PART';s=struct.unpack_from('<I',h,12)[0];crc=struct.unpack_from('<I',h,16)[0];v=bytearray(h[:s]);v[16:20]=bytes(4);assert zlib.crc32(v)==crc
  count,width=struct.unpack_from('<II',h,80);f.seek(struct.unpack_from('<Q',h,72)[0]*512);entries=f.read(count*width);assert zlib.crc32(entries)==struct.unpack_from('<I',h,88)[0]
  ids=[];geometry=[]
  for i in range(count):
   row=entries[i*width:(i+1)*width]
   if row[:16]!=bytes(16):ids.append(str(uuid.UUID(bytes_le=row[16:32])));geometry.append(list(struct.unpack_from('<QQ',row,32)))
  assert len(ids)==6
  f.seek(size-512);backup=f.read(512);assert backup[:8]==b'EFI PART' and backup[56:72]==h[56:72]
  v=bytearray(backup[:s]);crc=struct.unpack_from('<I',v,16)[0];v[16:20]=bytes(4);assert zlib.crc32(v)==crc
  f.seek(struct.unpack_from('<Q',backup,72)[0]*512);backup_entries=f.read(count*width);assert backup_entries==entries and zlib.crc32(backup_entries)==struct.unpack_from('<I',backup,88)[0]
 return {'disk_id':str(uuid.UUID(bytes_le=h[56:72])),'partition_ids':ids,'geometry':geometry,'GPT_CRC_primary_backup':True}
for a in ['arm64','amd64']:
 d=Path('build/a32cleanup-r1-'+a);base=metadata(d/'install-template.img');expected=json.loads(Path('evidence/a2.2-r8',a+'-assembly.json').read_text())
 for case in ['unlinkfail','syncfail','installed','normal']:
  p=d/(case+'.img');m=metadata(p);assert m['disk_id']!=base['disk_id'] and not set(m['partition_ids'])&set(base['partition_ids']);assert m['geometry']==base['geometry']
  with p.open('rb') as f:
   f.seek(expected['root_offset']);left=expected['root_bytes'];h=hashlib.sha256()
   while left:b=f.read(min(left,1048576));assert b;h.update(b);left-=len(b)
  assert h.hexdigest()==expected['root_sha256'];m.update({'image':str(p.resolve()),'bytes':p.stat().st_size,'root_A_sha256':h.hexdigest(),'root_A_bytes':expected['root_bytes'],'no_root_growth':True});out[a+'-'+case]=m
 assert out[a+'-normal']['disk_id']==out[a+'-installed']['disk_id']
 assert len({out[a+'-'+c]['disk_id'] for c in ['unlinkfail','syncfail','installed']})==3
 assert len({x for c in ['unlinkfail','syncfail','installed'] for x in out[a+'-'+c]['partition_ids']})==18
(E/'image-identity.json').write_text(json.dumps({'result':'verified','cases':out},indent=2)+'\n');print('A32_IMAGE_PAYLOAD_GPT_PASS')
