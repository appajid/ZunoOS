from pathlib import Path
import json,hashlib,sys,stat

def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def verify(package,arch,pin,template):
 manifest=package/'candidate.json'
 if not stat.S_ISREG(manifest.lstat().st_mode) or manifest.stat().st_nlink!=1:raise ValueError('nonregular inventory')
 if sha(manifest)!=pin:raise ValueError('inventory pin mismatch')
 m=json.loads(manifest.read_text())
 if m.get('format')!='ZUNO_INSTALL_TOOLS_V1' or m.get('arch')!=arch:raise ValueError('package architecture/format mismatch')
 expected=set(m['files'])|{'candidate.json'}
 if set(p.name for p in package.iterdir())!=expected:raise ValueError('missing or unexpected package member')
 for name,record in m['files'].items():
  p=package/name
  if '/' in name or name in ['.','..'] or not stat.S_ISREG(p.lstat().st_mode) or p.stat().st_nlink!=1:raise ValueError('nonregular package member')
  if p.stat().st_size!=record['bytes'] or sha(p)!=record['sha256']:raise ValueError('package member mismatch')
 if (package/'install-source.pin').read_text()!=f"{arch} {m['template']['sha256']}\n":raise ValueError('source pin mismatch')
 if not stat.S_ISREG(template.lstat().st_mode) or template.stat().st_size!=m['template']['bytes'] or sha(template)!=m['template']['sha256']:raise ValueError('paired template mismatch')
 return m
if __name__=='__main__':
 p,arch,pin,template=sys.argv[1:];verify(Path(p),arch,pin,Path(template));print('A32_PACKAGE_VERIFIED',arch)
