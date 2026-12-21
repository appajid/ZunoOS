from pathlib import Path
import struct,json,hashlib
E=Path('evidence/a2.2-r6');out={}
for a in ['arm64','amd64']:
 rows={}
 for p in sorted(Path('build',f'a22-native-r10-{a}').iterdir()):
  b=p.read_bytes();assert b[:6]==b'\x7fELF\x02\x01';kind,machine=struct.unpack_from('<HH',b,16);assert kind==3 and machine==(183 if a=='arm64' else 62)
  phoff=struct.unpack_from('<Q',b,32)[0];entsize,count=struct.unpack_from('<HH',b,54)
  seg=[struct.unpack_from('<IIQQQQQQ',b,phoff+i*entsize) for i in range(count)]
  load=[s for s in seg if s[0]==1];assert load and all(s[1]&3!=3 for s in load)
  assert any(s[0]==0x6474e551 and s[1]&1==0 for s in seg)
  assert any(s[0]==0x6474e552 for s in seg)
  if a=='arm64':
   if p.name=='zuno-app-runtime':
    old=Path('build/m10.10-final-arm64/zuno-app-runtime').read_bytes();off=struct.unpack_from('<Q',old,32)[0];es,num=struct.unpack_from('<HH',old,54);baseline=max(struct.unpack_from('<IIQQQQQQ',old,off+i*es)[7] for i in range(num) if struct.unpack_from('<I',old,off+i*es)[0]==1);assert max(s[7] for s in load)==baseline==65536
   else:assert max(s[7] for s in load)<=4096
  rows[p.name]={'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'PIE':True,'W_X_separate':True,'NX_stack':True,'RELRO':True,'max_load_alignment':max(s[7] for s in load)}
 out[a]=rows
(E/'elf-audit.json').write_text(json.dumps({'result':'verified','ELF':out},indent=2)+'\n');print('A22_ELF_AUDIT_PASS')
