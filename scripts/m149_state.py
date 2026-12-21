from pathlib import Path
import hashlib,stat

def snapshot(root):
 root=Path(root);tree={}
 for p in sorted((root/'zuno-user').rglob('*')):
  s=p.lstat();assert not p.is_symlink()
  row={'type':'file' if p.is_file() else 'directory' if p.is_dir() else 'other','mode':stat.S_IMODE(s.st_mode),'uid':s.st_uid,'gid':s.st_gid}
  if p.is_file():row['sha256']=hashlib.sha256(p.read_bytes()).hexdigest()
  tree[str(p.relative_to(root/'zuno-user'))]=row
 receipt=root/'rauc/update-receipt';s=receipt.stat();assert s.st_uid==0 and stat.S_IMODE(s.st_mode)==0o600
 parts=receipt.read_text().split();assert len(parts)==3 and len(parts[0])==32 and all(c in '0123456789abcdef' for c in parts[0]) and parts[1]=='A' and parts[2] in ['ready','pending']
 shadow=root/'identity/shadow';s=shadow.stat();assert s.st_uid==0 and stat.S_IMODE(s.st_mode)==0o600
 rows=dict((line.split(':')[0],line.split(':')[1]) for line in shadow.read_text().splitlines());assert rows['root'].startswith(('!','*')) and rows['zuno'].startswith('$')
 assert not (root/'qa-tools').exists() and not list((root/'inbox').iterdir())
 assert not (root/'rauc/local-candidate.raucb').exists()
 return {'user_tree':tree,'machine_id':(root/'identity/machine-id').read_text().strip(),'shadow_sha256':hashlib.sha256(shadow.read_bytes()).hexdigest(),'receipt_sha256':hashlib.sha256(receipt.read_bytes()).hexdigest(),'receipt_state':parts[2],'installation_sha256':hashlib.sha256((root/'installation-complete').read_bytes()).hexdigest(),'normal_state_no_qa_tools':True}
