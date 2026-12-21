#!/usr/bin/env python3
import os,stat,hashlib,json,sys
from pathlib import Path

def tree(root,sub):
 base=Path(root)/sub;h=hashlib.sha256();count=0
 if not base.exists():return {'exists':False}
 for folder,dirs,files in os.walk(base,followlinks=False):
  dirs.sort();files.sort()
  for name in dirs+files:
   p=Path(folder)/name;s=p.lstat();h.update(os.fsencode(str(p.relative_to(base))));h.update(f'{s.st_mode}:{s.st_uid}:{s.st_gid}'.encode())
   if stat.S_ISLNK(s.st_mode):h.update(os.fsencode(os.readlink(p)))
   elif stat.S_ISREG(s.st_mode):
    with p.open('rb') as f:h.update(hashlib.file_digest(f,'sha256').digest())
   count+=1
 return {'exists':True,'entries':count,'sha256':h.hexdigest()}
r={}
for sub in ['var/lib/zuno-user','var/lib/zuno-windows','var/log/zuno-hardware']:
 a=tree(sys.argv[1],sub);b=tree(sys.argv[2],sub);assert a==b,sub+' changed';r[sub]=a
print(json.dumps({'result':'preserved','trees':r},indent=2))
