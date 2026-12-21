from pathlib import Path
import hashlib,json,struct,zlib,uuid
E=Path('evidence/a3.1-r1');out={}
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
 m=json.loads((E/(a+'-recovery-manifest.json')).read_text());base=json.loads(Path('evidence/a2.4-r3',a+'-normal-gpt.json').read_text())['partitiontable']
 for case in ['wrong-keys','damaged','recovered']:
  p=(Path('build/a31-r2-amd64/recovered.img') if a=='amd64' and case=='recovered' else Path('build/a31-r1-'+a)/(case+'.img'));assert p.stat().st_mode&511==0o444
  v=metadata(p);assert v['disk_id']==m['disk_guid']
  assert v['partition_ids']==[r['uuid'].lower() for r in base['partitions']]
  assert v['geometry']==[[r['start'],r['start']+r['size']-1] for r in base['partitions']]
  out[a+'-'+case]=v
(E/'gpt-verification.json').write_text(json.dumps({'result':'verified','cases':out},indent=2)+'\n');print('A31_GPT_IDENTITY_PASS')
