from pathlib import Path
import json,hashlib,struct,subprocess
E=Path('evidence/a2.1-r4')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
assert json.loads((E/'compiler-shutdown-final.json').read_text())['root_readonly']
proof={};sources={}
for a,machine in [('arm64',183),('amd64',62)]:
 d=Path(f'build/a21-r6-{a}')
 for folder,source in [('session',Path('auth/session')),('a2',Path('tests/a2'))]:
  for p in source.rglob('*'):
   if p.is_file():
    frozen=E/f'frozen-sdk-{a}-r6'/folder/p.relative_to(source);assert p.read_bytes()==frozen.read_bytes(),p;sources[str(p)]=sha(p)
 sdk={Path(n).name:h for h,n in (line.split(maxsplit=1) for line in (E/f'{a}-SDK-binaries.sha256').read_text().splitlines())}
 elf={}
 for h,n in (line.split(maxsplit=1) for line in (d/'tools/SHA256SUMS').read_text().splitlines()):assert sha(d/'tools'/n)==h,n
 for name,h in sdk.items():
  if name=='lifetime-before':continue
  p=d/'tools'/name;assert sha(p)==h,name;b=p.read_bytes();assert b[:5]==b'\x7fELF\x02' and struct.unpack_from('<H',b,18)[0]==machine
  off=struct.unpack_from('<Q',b,32)[0];size,count=struct.unpack_from('<HH',b,54);ph=[struct.unpack_from('<IIQQQQQQ',b,off+i*size) for i in range(count)]
  assert all(not (x[1]&1 and x[1]&2) and x[7]<=4096 for x in ph if x[0]==1)
  assert any(x[0]==0x6474e552 for x in ph) and any(x[0]==0x6474e551 and not x[1]&1 for x in ph)
  now=False
  for x in ph:
   if x[0]==2:
    for pos in range(x[2],x[2]+x[5],16):
     tag,value=struct.unpack_from('<QQ',b,pos);now |= tag==24 or tag==30 and bool(value&8) or tag==0x6ffffffb and bool(value&1)
  assert now
  if name=='session-owner':assert len(b)<=65536
  elf[name]={'bytes':len(b),'sha256':h,'ELF4KiB_WX_NX_RELRO_NOW':True}
 old=json.loads(Path('evidence/a2.1-r2/runtime-ready-r4.json').read_text())['profiles'][a]['ELF']['session-owner']['sha256'];assert sha(d/'tools/owner-before')==old
 assert (d/'tools/agent.sh').read_bytes()==Path('tests/a2/agent.sh').read_bytes()
 normal=(d/'initrd.img').read_bytes();observer=(d/'observer-initrd.img').read_bytes();assert observer.startswith(normal)
 side=json.loads((E/f'{a}-sidecar.json').read_text());assert side['entries']['scripts/init-bottom/01-zuno-m147']==sha(Path('tests/a2/initramfs-bottom')) and side['observer_sha256']==sha(d/'observer-initrd.img')
 proof[a]={'profile':str(d.resolve()),'ELF':elf,'observer_sha256':sha(d/'observer-initrd.img'),'normal_prefix_identical':True}
cfg=json.loads(Path('config/storage.local.json').read_text());image=Path(cfg['workspace'])/'work'/cfg['builder_image']
r=subprocess.run(['qemu-img','check',str(image)],capture_output=True,text=True);(E/'compiler-container-check.txt').write_text(r.stdout+r.stderr);assert r.returncode==0
(E/'runtime-ready-r6.json').write_text(json.dumps({'result':'verified','profiles':proof,'product_sources':sources,'controller_sha256':sha(Path('scripts/run-a21-r6.py')),'compiler_stopped_container_check':True},indent=2)+'\n')
print('A21_RUNTIME_INPUTS_VERIFIED')
