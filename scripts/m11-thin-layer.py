#!/usr/bin/env python3
"""Assemble a CLI-only foreign runtime from exact installed Debian package files."""
from pathlib import Path
import sys,re,json,os,subprocess,stat
src,dst,ev=map(Path,sys.argv[1:4]);packages={}
for para in (src/'var/lib/dpkg/status').read_text().split('\n\n'):
 fields={};key=None
 for line in para.splitlines():
  if line[:1].isspace() and key:fields[key]+=' '+line.strip()
  elif ': ' in line:key,v=line.split(': ',1);fields[key]=v
 if fields.get('Status')=='install ok installed':packages[fields['Package']]=fields
providers={}
for name,p in packages.items():
 for item in p.get('Provides','').split(','):
  m=re.match(r'\s*([a-z0-9+.-]+)',item)
  if m:providers.setdefault(m[1],[]).append(name)
selected=set()
def add(name):
 if name in selected:return
 assert name in packages,name;selected.add(name);p=packages[name]
 for item in (p.get('Pre-Depends','')+','+p.get('Depends','')).split(','):
  if not item.strip():continue
  options=[]
  for option in item.split('|'):
   m=re.match(r'\s*([a-z0-9+.-]+)',option)
   if m:options.append(m[1])
  choice=next((x for x in options if x in packages),None)
  if not choice:choice=next((providers[x][0] for x in options if x in providers),None)
  assert choice,(name,item);add(choice)
for name in ['base-files','base-passwd','dash','coreutils','diffutils','libc-bin','wine64','fonts-wine','fonts-dejavu-core']:
 if name in packages:add(name)
for name in ['wine64','libwine']:assert name in selected
files=set()
for name in selected:
 p=packages[name];info=src/'var/lib/dpkg/info';lst=info/(name+':'+p['Architecture']+'.list')
 if not lst.exists():lst=info/(name+'.list')
 assert lst.exists(),name
 for line in lst.read_text().splitlines():
  path=line.lstrip('/');parts=Path(path).parts
  if not path or path=='.' or '..' in parts:continue
  if path.startswith(('usr/share/man','usr/share/locale','var/cache','var/log','run/','tmp/')):continue
  if path.startswith('usr/share/doc/') and Path(path).name!='copyright':continue
  if path in ['etc/shadow','etc/gshadow','etc/passwd','etc/group','etc/hostname','etc/hosts','etc/nsswitch.conf']:continue
  try:(src/path).lstat()
  except FileNotFoundError:continue
  files.add(path)
for name in ['bin','sbin','lib','lib64']:
 if (src/name).is_symlink():files.add(name)
files.add('usr/share/zunoos/windows/7z2606-x64.exe')
size=sum((src/p).lstat().st_size for p in files if stat.S_ISREG((src/p).lstat().st_mode))
record={'source_root':str(src),'source_packages':{n:{k:packages[n].get(k) for k in ['Version','Architecture','Installed-Size']} for n in sorted(selected)},'selected_files':len(files),'regular_file_logical_bytes':size,'excluded':'kernel, firmware, native desktop, package manager, manuals, translated UI catalogs; runtime source copyrights retained','cli_only':True}
ev.write_text(json.dumps(record,indent=2)+'\n');print('M11_THIN_SELECTED',len(selected),len(files),size,flush=True)
assert size<=1024**3-32*1024**2,'selected runtime needs further reduction'
for p in ['usr/bin','usr/sbin','usr/lib','usr/lib64','etc','var/lib/zuno-translation','tmp','dev','proc','sys','run']:(dst/p).mkdir(parents=True,exist_ok=True)
listing=ev.with_suffix('.files0');listing.write_bytes(b''.join(p.encode()+b'\0' for p in sorted(files)))
p=subprocess.Popen(['tar','-C',str(src),'--null','--no-recursion','-cf','-','-T',str(listing)],stdout=subprocess.PIPE)
try:subprocess.run(['tar','-C',str(dst),'-xf','-'],stdin=p.stdout,check=True)
finally:p.stdout.close()
assert p.wait()==0
(dst/'tmp').chmod(0o1777)
(dst/'etc/passwd').write_text('root:x:0:0:root:/root:/bin/sh\nzuno-translation:x:984:984:Translation:/var/lib/zuno-translation:/usr/sbin/nologin\n')
(dst/'etc/group').write_text('root:x:0:\nzuno-translation:x:984:\n')
(dst/'etc/shadow').write_text('root:!:0:0:99999:7:::\nzuno-translation:!:0:0:99999:7:::\n');(dst/'etc/shadow').chmod(0o600)
(dst/'etc/nsswitch.conf').write_text('passwd: files\ngroup: files\nshadow: files\nhosts: files dns\n')
(dst/'etc/hosts').write_text('127.0.0.1 localhost zunoos\n::1 localhost\n');(dst/'etc/hostname').write_text('zunoos\n')
subprocess.run(['chroot',str(dst),'/sbin/ldconfig','-X'],check=True)
record['filesystem_allocated_bytes']=int(subprocess.check_output(['du','-sx','--block-size=1',str(dst)]).split()[0]);assert record['filesystem_allocated_bytes']<=1024**3
record['result']='foreign runtime assembled; execution verification pending';ev.write_text(json.dumps(record,indent=2)+'\n')
print('M11_THIN_ASSEMBLED',record['filesystem_allocated_bytes'],flush=True)
