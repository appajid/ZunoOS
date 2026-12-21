#!/usr/bin/env python3
from pathlib import Path
import sys,json,re
arch=sys.argv[1];E=Path('evidence/m12-k734r2');records={}
for name in ['installed','identity-repeat']:
 s=(E/f'{arch}-{name}-identities.txt').read_text();rows={}
 for l in s.splitlines():
  device=l.split(': ',1)[0];n=re.search(r'p([1-6])$',device)
  if not n:continue
  rows[n[1]]=dict(re.findall(r'(\w+)="([^"]*)"',l))
 for n in ['2','3','6']:assert rows[n].get('UUID'),(name,n,rows)
 records[name]=rows
for n in ['2','3','6']:assert records['installed'][n]['UUID']!=records['identity-repeat'][n]['UUID']
(E/f'{arch}-identity-qualification.json').write_text(json.dumps({'result':'verified','all_persistent_filesystem_ids_distinct':True,'scope':'two independent installs; deliberate recovery/boot clones retain their original identity','ids':records},indent=2)+'\n');print('M12_UNIQUE_IDENTITY_PASS',arch)
