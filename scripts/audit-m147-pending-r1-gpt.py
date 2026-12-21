#!/usr/bin/env python3
from pathlib import Path
import sys,json,struct,zlib,uuid
arch,case=sys.argv[1:];p=Path(f'build/m147-r5-{arch}/{case}.img');size=p.stat().st_size;heads=[];tables=[]
with p.open('rb') as f:
 for offset in [512,size-512]:
  f.seek(offset);h=bytearray(f.read(512));assert h[:8]==b'EFI PART';n=struct.unpack_from('<I',h,12)[0];assert n==92;crc=struct.unpack_from('<I',h,16)[0];h[16:20]=b'\0'*4;assert zlib.crc32(h[:n])==crc
  lba,count,length,ec=struct.unpack_from('<QIII',h,72);assert (count,length)==(128,128);f.seek(lba*512);t=f.read(count*length);assert zlib.crc32(t)==ec;heads.append(h);tables.append(t)
assert tables[0]==tables[1] and heads[0][56:72]==heads[1][56:72]
partitions=[]
for entry in [tables[0][i:i+128] for i in range(0,16384,128)]:
 if entry[:16]==b'\0'*16:continue
 first,last=struct.unpack_from('<QQ',entry,32);assert first<=last<size//512;partitions.append({'guid':str(uuid.UUID(bytes_le=bytes(entry[16:32]))),'first_lba':first,'last_lba':last})
assert len(partitions)==6 and len({x['guid'] for x in partitions})==6
assert partitions[-1]['first_lba']==2242*2048 and partitions[-1]['last_lba']==2754*2048-1
r={'result':'verified','arch':arch,'case':case,'disk_guid':str(uuid.UUID(bytes_le=bytes(heads[0][56:72]))),'partitions':partitions,'primary_backup_headers_and_table_crcs':True,'bytes':size}
Path(f'evidence/m14.7-pending-r1/{arch}-{case}-gpt-audit.json').write_text(json.dumps(r,indent=2)+'\n');print('M12_GPT_AUDIT_PASS',arch,case)
