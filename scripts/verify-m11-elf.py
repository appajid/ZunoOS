#!/usr/bin/env python3
import struct,json,hashlib
from pathlib import Path
results={}
for arch in ['arm64','amd64']:
 d=Path(f'build/m11-native-bins-{arch}');items={}
 paths={'zuno-settings':d/'zuno-settings','zuno-controls':(Path('build/m11-final-bin-arm64/zuno-controls') if arch=='arm64' else d/'zuno-controls'),'zuno-compat':Path('build/m11-final-bin-arm64/zuno-compat') if arch=='arm64' else Path('build/m11-r4-bin-amd64/zuno-compat')}
 if arch=='arm64':paths['wine-ntdll.so']=Path('build/m11-wine-fix/ntdll-4k.so')
 for name,p in paths.items():
  b=p.read_bytes();assert b[:6]==b'\x7fELF\x02\x01';h=struct.unpack_from('<16sHHIQQQIHHHHHH',b);assert h[1]==3 and h[2]==(183 if arch=='arm64' else 62)
  ph=[struct.unpack_from('<IIQQQQQQ',b,h[5]+i*h[9]) for i in range(h[10])];loads=[x for x in ph if x[0]==1];assert loads and all(x[1]&3!=3 for x in loads)
  assert any(x[1]==4 for x in loads) and any(x[0]==0x6474e552 for x in ph)
  assert any(x[0]==0x6474e551 and not x[1]&1 for x in ph)
  if arch=='arm64':assert all(x[7]<=4096 for x in loads)
  items[name]={'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'pie_or_shared':True,'no_writable_executable_load':True,'non_executable_stack':True,'relro':True,'max_load_alignment':max(x[7] for x in loads)}
 assert items['zuno-settings']['bytes']-Path(f'build/m10.10-final-{arch}/zuno-settings').stat().st_size<=16384
 assert items['zuno-compat']['bytes']<=524288
 results[arch]=items
Path('evidence/m11/final-elf-layout.json').write_text(json.dumps(results,indent=2)+'\n');print('M11_ELF_LAYOUT_AND_CODE_SIZE_PASS')
