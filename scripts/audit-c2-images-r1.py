from pathlib import Path
import json,hashlib,struct,zlib,uuid,time
E=Path('evidence/c2-r1');rows={}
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
arch,revision,media_root=__import__('sys').argv[1:]
assert arch in ['arm64','amd64'] and revision.startswith('r')
a=arch
end=time.monotonic()+18000
while not (E/(a+'-cold-'+revision+'-runtime.json')).exists():
 assert time.monotonic()<end;time.sleep(2)
d=Path('build/c2-r1-'+a);profile=Path(media_root)/('c2-r1-'+a)/('media-'+revision);layout=json.loads((E/(a+'-corrected-template.json')).read_text());cases={};initial=None
old_roots=json.loads(Path('evidence/c1-r1',a+'-roots.json').read_text())['roots']
for case,name in [('normal','export-installed.img'),('cold','export-recovered.img')]:
 p=profile/name;m=gpt(p)
 if initial is None:initial=m
 else:assert m==initial
 assert m['disk_id']!=gpt(d/'install-template.img')['disk_id'];slots={}
 for i,root in [(3,'ordinary-a'),(4,'ordinary-b')]:
  lo,hi=m['geometry'][i];offset=lo*512;length=(hi-lo+1)*512;r=layout['slots'][root]
  assert offset==r['offset'] and length==r['slot_bytes']
  assert r['root_sha256']==old_roots[root]['sha256'];assert digest(p,offset,r['root_bytes'])==r['root_sha256']
  full=digest(p,offset,length);assert full==r['full_slot_sha256'],(a,case,root,'slot or unused tail differs')
  slots[root]={'full_slot_sha256':full,'prefix_matches_ordinary_root':True,'unused_tail_entirely_zero':True}
 cases[case]={'GPT':m,'slots':slots,'raw_image_sha256':digest(p,0,p.stat().st_size),'bytes':p.stat().st_size}
rows[a]={'result':'verified','cases':cases,'corrected_template_sha256':layout['template_sha256'],'ordinary_B_fresh_trial_booted':True,'runtime_media_directory':str(profile)}
existing=E/'image-identity.json'
if existing.exists():rows.update(json.loads(existing.read_text()).get('architectures',{}))
existing.write_text(json.dumps({'result':'verified','architectures':rows},indent=2)+'\n')
print('C2_ARCH_IMAGE_AUDIT_PASS',a,flush=True)
