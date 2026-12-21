from pathlib import Path
import struct,json,hashlib
rows={}
for a,machine in [('arm64',183),('amd64',62)]:
 p=Path(f'build/m146-r4-{a}/notify-owner');b=p.read_bytes();assert b[:6]==b'\x7fELF\x02\x01' and len(b)<=65536
 h=struct.unpack_from('<HHIQQQIHHHHHH',b,16);assert h[1]==machine;off=h[4];entsize=h[8];n=h[9];assert entsize==56
 ph=[struct.unpack_from('<IIQQQQQQ',b,off+i*entsize) for i in range(n)];loads=[x for x in ph if x[0]==1];assert loads
 assert all(x[7]==4096 and x[1]&3!=3 for x in loads)
 assert any(x[0]==0x6474e551 and x[1]&1==0 for x in ph)
 assert any(x[0]==0x6474e552 for x in ph)
 rows[a]={'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'machine':machine,'alignment':4096,'W_X_NX_RELRO':True,'scope':'QA-only persistent-connection ownership client; no new product binary/daemon'}
Path('evidence/m14.6-r4/owner-elf-audit.json').write_text(json.dumps({'result':'verified','architectures':rows},indent=2)+'\n')
print('M146_OWNER_ELF_VERIFIED')
