#!/usr/bin/env python3
from pathlib import Path
import sys,json,hashlib,struct
arch,case=sys.argv[1:];D=Path(f'build/m142-r5-{arch}');image=D/(case+'.img');expected=json.loads((D/'payload-image-hashes.json').read_text());rows={}
with image.open('rb') as f:
 for slot,offset,version in [('A',194*1024**2,'v1'),('B',1218*1024**2,'v2' if case in ['update','stalled-update','interrupted-update'] else 'badboot' if case=='badboot' else None)]:
  f.seek(offset);n=expected[version]['bytes'] if version else 1024**3;h=hashlib.sha256();left=n;zero=True
  while left:
   b=f.read(min(left,4*1024**2));assert b;h.update(b);zero=zero and not any(b);left-=len(b)
  if version:assert h.hexdigest()==expected[version]['sha256'],(arch,case,slot)
  else:assert zero
  rows[slot]={'version':version,'bytes_checked':n,'sha256':h.hexdigest()}
 env=dict(x.split('=',1) for x in Path(f'evidence/m14.2-r5/{arch}-{case}-grubenv.txt').read_text().splitlines() if '=' in x)
 if case in ['update','stalled-update','interrupted-update']:assert env['B_OK']=='1' and env['B_TRY']=='0' and env['ORDER'].split()[0]=='B'
 elif case=='badboot':assert env['A_OK']=='1' and env['A_TRY']=='0' and env['B_TRY']=='1'
 else:assert env['A_OK']=='1' and env['A_TRY']=='0'
Path(f'evidence/m14.2-r5/{arch}-{case}-slots-audit.json').write_text(json.dumps({'result':'verified','slots':rows,'grubenv':env},indent=2)+'\n');print('M12_SLOT_AUDIT_PASS',arch,case)
