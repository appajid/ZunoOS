from pathlib import Path
import json,hashlib,struct,zlib,os
E=Path('evidence/c2-r1')
def sha(p,offset=0,length=None):
 h=hashlib.sha256()
 with p.open('rb') as f:
  f.seek(offset);left=p.stat().st_size-offset if length is None else length
  while left:b=f.read(min(left,1048576));assert b;h.update(b);left-=len(b)
 return h.hexdigest()
for a in ['arm64','amd64']:
 old=Path('build/c1-r2-'+a);src=old/'install-template.img';d=Path('build/c2-r1-'+a);dst=d/'install-template.img';assert not dst.exists();size=src.stat().st_size
 with src.open('rb') as f:
  f.seek(512);h=f.read(512);assert h[:8]==b'EFI PART' and struct.unpack_from('<II',h,80)==(128,128);v=bytearray(h[:92]);v[16:20]=bytes(4);assert zlib.crc32(v)==struct.unpack_from('<I',h,16)[0]
  f.seek(1024);table=f.read(16384);assert zlib.crc32(table)==struct.unpack_from('<I',h,88)[0];slots=[tuple(n*512 for n in struct.unpack_from('<QQ',table,i*128+32)) for i in [3,4]];slots=[(start,end+512) for start,end in slots];assert slots[0][1]==slots[1][0]
 with src.open('rb') as source,dst.open('xb') as out:
  out.truncate(size)
  for lo,hi in [(0,slots[0][0]),(slots[1][1],size)]:
   source.seek(lo);out.seek(lo);left=hi-lo
   while left:
    b=source.read(min(left,1048576));assert b
    if b.count(0)!=len(b):out.write(b)
    else:out.seek(len(b),1)
    left-=len(b)
  for (start,end),name in zip(slots,['ordinary-a','ordinary-b']):
   root=old/(name+'.squashfs');assert root.stat().st_size<end-start;out.seek(start)
   with root.open('rb') as r:
    while b:=r.read(1048576):out.write(b)
  out.flush();os.fsync(out.fileno())
 records={}
 for (start,end),name in zip(slots,['ordinary-a','ordinary-b']):
  root=old/(name+'.squashfs');n=root.stat().st_size;h=sha(root);assert sha(dst,start,n)==h
  expected=hashlib.sha256()
  with root.open('rb') as r:
   while b:=r.read(1048576):expected.update(b)
  zeros=bytes(1048576);left=end-start-n
  while left:nbytes=min(left,len(zeros));expected.update(zeros[:nbytes]);left-=nbytes
  full=sha(dst,start,end-start);assert full==expected.hexdigest();records[name]={'offset':start,'slot_bytes':end-start,'root_bytes':n,'root_sha256':h,'full_slot_sha256':full,'unused_tail_entirely_zero':True}
 assert sha(dst,0,slots[0][0])==sha(src,0,slots[0][0]);assert sha(dst,slots[1][1],size-slots[1][1])==sha(src,slots[1][1],size-slots[1][1])
 dst.chmod(0o444);(E/(a+'-corrected-template.json')).write_text(json.dumps({'result':'verified corrected paired ordinary template','template_sha256':sha(dst),'template_bytes':size,'slots':records,'non_slot_regions_preserved':True,'old_C1_paired_template_claim_withdrawn':True,'fresh_gpt_does_not_resize_partitions':True,'source_C1_files_preserved':True},indent=2)+'\n');print('C2_TEMPLATE_LAYOUT_CORRECTED',a,flush=True)
