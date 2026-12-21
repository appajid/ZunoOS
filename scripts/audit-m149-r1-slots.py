from pathlib import Path
import sys,json,hashlib
arch,case=sys.argv[1:];E=Path('evidence/m14.9-r1');image=Path(f'build/m149-r1-{arch}/{case}.img');expected=json.loads(Path(f'build/m148-r1-{arch}/payload-image-hashes.json').read_text());rows={}
with image.open('rb') as f:
 for slot,offset,version in [('A',194*1024**2,'v1'),('B',1218*1024**2,'v2' if case=='candidate' else 'badboot')]:
  f.seek(offset);n=expected[version]['bytes'];left=n;h=hashlib.sha256()
  while left:
   b=f.read(min(left,4*1024**2));assert b;h.update(b);left-=len(b)
  assert h.hexdigest()==expected[version]['sha256'];rows[slot]={'version':version,'bytes':n,'sha256':h.hexdigest()}
 env=dict(line.split('=',1) for line in (E/f'{arch}-{case}-final-grubenv.txt').read_text().splitlines() if '=' in line)
 assert env=={'ORDER':'B A','A_OK':'1','A_TRY':'0','B_OK':'1','B_TRY':'0' if case=='candidate' else '1'},env
 (E/f'{arch}-{case}-slots-audit.json').write_text(json.dumps({'result':'verified','actual_slot_payloads_byte_identical_to_accepted_M14_8':True,'slots':rows,'grubenv':env},indent=2)+'\n')
print('M149_SLOTS_VERIFIED',arch,case)
