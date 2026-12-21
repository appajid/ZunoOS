#!/usr/bin/env python3
from pathlib import Path
import re,json,hashlib
rows={}
for a in ['arm64','amd64']:
 ep=Path('evidence/m13-r20');assert json.loads((ep/f'{a}-soak.json').read_text())['result']=='verified'
 p=ep/f'{a}-boot1.serial.log';raw=p.read_text(errors='replace');assert 'M13_PAGE_SIZE=4096' in raw
 text=re.sub(r'^.*?m9-test-agent\[\d+\]: ','',raw,flags=re.M);samples=[]
 for chunk in text.split('M13_DONE command=SAMPLE')[:-1]:
  b=chunk[chunk.rfind('M13_COMMAND_RECEIVED'):]
  pages=re.findall(r'^\s*count:\s*(\d+)',b,re.M);assert pages
  samples.append({'per_cpu_free_list_kib':sum(map(int,pages))*4})
 assert len(samples)==15,(a,len(samples))
 rows[a]={'source_serial_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'per_cpu_free_list_kib_min':min(x['per_cpu_free_list_kib'] for x in samples),'per_cpu_free_list_kib_max':max(x['per_cpu_free_list_kib'] for x in samples),'samples':samples}
Path('evidence/m13-final/allocator-final-counters.json').write_text(json.dumps({'result':'verified observations','policy_fraction':256,'page_bytes':4096,'scope':'allocator reserves; not application working-set reduction or general throughput qualification','architectures':rows},indent=2)+'\n')
print('M13_FINAL_ALLOCATOR_COUNTERS_VERIFIED')
