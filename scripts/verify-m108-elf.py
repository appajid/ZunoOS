#!/usr/bin/env python3
"""Verify the executable's actual load layout against the current kernel profile."""
from pathlib import Path
import struct,json,hashlib
repo=Path(__file__).resolve().parents[1];out={}
assert 'M108_TARGET_KERNEL_4K_VERIFIED' in (repo/'evidence/m10.8/target-page-size.log').read_text()
for arch,machine in [('arm64',183),('amd64',62)]:
 p=repo/f'build/m10.8-{arch}/zuno-settings';b=p.read_bytes();assert b[:6]==b'\x7fELF\x02\x01';assert struct.unpack_from('<HH',b,16)==(3,machine)
 off=struct.unpack_from('<Q',b,32)[0];stride,n=struct.unpack_from('<HH',b,54);segments=[struct.unpack_from('<IIQQQQQQ',b,off+i*stride) for i in range(n)];loads=[x for x in segments if x[0]==1]
 assert len(loads)>=4
 assert all(x[7]==4096 and x[2]%4096==x[3]%4096 for x in loads)
 assert all(not(x[1]&1 and x[1]&2) for x in loads)
 assert any(x[1]==4 for x in loads) and any(x[1]==5 for x in loads) and any(x[1]==6 for x in loads)
 assert any(x[0]==0x6474e551 and not x[1]&1 for x in segments),'executable stack'
 assert any(x[0]==0x6474e552 for x in segments),'RELRO absent'
 base=repo/f'build/m10.7-{arch}/zuno-settings';growth=len(b)-base.stat().st_size;assert growth<=24576,'24 KiB size budget'
 out[arch]={'result':'verified','sha256':hashlib.sha256(b).hexdigest(),'native_bytes':len(b),'growth_bytes':growth,'kernel_profile_page_bytes':4096,'pie':True,'no_writable_executable_load':True,'read_only_data_segment':True,'non_executable_stack':True,'relro':True,'loads':[{'flags':x[1],'offset':x[2],'virtual':x[3],'file_bytes':x[5],'alignment':x[7]} for x in loads]}
(repo/'evidence/m10.8/elf-layout-verified.json').write_text(json.dumps(out,indent=2)+'\n');print('M108_ELF_LAYOUT_VERIFIED',json.dumps({a:x['native_bytes'] for a,x in out.items()}))
