from pathlib import Path
import json,hashlib,struct,zlib,uuid,time
E=Path('evidence/c1-r1');rows={}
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
 end=time.monotonic()+14400
 while not (E/(a+'-updates-runtime.json')).exists():
  assert time.monotonic()<end;time.sleep(2)
 d=Path('build/c1-r2-'+a);source=d/'normal.img';p=d/'trust.img';m0=gpt(source);assert gpt(p)==m0
 clone=json.loads((E/(a+'-QA-clone.json')).read_text());assert digest(source,0,source.stat().st_size)==clone['ordinary_image_sha256']
 slots={}
 for index,name,layers in [(3,'A',['qa-a','qa-badhealth','qa-b']),(4,'B',['qa-a','qa-b'])]:
  start,end=m0['geometry'][index];offset=start*512;length=(end-start+1)*512
  # Model actual prefix writes in order, including the intentional failed-health image.
  cuts=sorted(set([0,length]+[(d/(n+'.squashfs')).stat().st_size for n in layers]));expected=hashlib.sha256()
  for lo,hi in zip(cuts,cuts[1:]):
   winner=next((d/(n+'.squashfs') for n in reversed(layers) if (d/(n+'.squashfs')).stat().st_size>=hi),None)
   with (winner or source).open('rb') as f:
    f.seek(lo if winner else offset+lo);left=hi-lo
    while left:b=f.read(min(left,1048576));assert b;expected.update(b);left-=len(b)
  actual=digest(p,offset,length);assert actual==expected.hexdigest(),(a,name,'full slot differs from modeled writes')
  slots[name]={'full_slot_sha256':actual,'ordered_prefix_writes':layers,'modeled_full_slot_exact':True,'final_root_sha256':digest(p,offset,(d/'qa-b.squashfs').stat().st_size)}
 p.chmod(0o444)
 rows[a]={'result':'verified','GPT':m0,'slots':slots,'ordinary_source_preserved':True,'ordinary_image_sha256':clone['ordinary_image_sha256'],'runtime_sha256':digest(p,0,p.stat().st_size),'bytes':p.stat().st_size}
 print('C1_ARCH_IMAGE_AUDIT_PASS',a,flush=True)
(E/'image-identity.json').write_text(json.dumps({'result':'verified','architectures':rows},indent=2)+'\n');print('C1_IMAGE_IDENTITY_PASS')
