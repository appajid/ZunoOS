#!/usr/bin/env python3
import json,hashlib,os,stat,sys
from pathlib import Path
root=Path(sys.argv[1]);rows={}
for p in [root,*sorted(root.rglob('*'))]:
 st=p.lstat();row={'mode':stat.S_IMODE(st.st_mode),'type':stat.S_IFMT(st.st_mode),'uid':st.st_uid,'gid':st.st_gid}
 if stat.S_ISREG(st.st_mode):row['sha256']=hashlib.sha256(p.read_bytes()).hexdigest()
 elif stat.S_ISLNK(st.st_mode):row['link']=os.readlink(p)
 rows[str(p.relative_to(root))]=row
Path(sys.argv[2]).write_text(json.dumps(rows,sort_keys=True,indent=2)+'\n')
