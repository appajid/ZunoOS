#!/usr/bin/env python3
from pathlib import Path
import sys,json,hashlib,stat
root=Path(sys.argv[1]);a=sys.argv[2];E=Path('evidence/m13-r17');old=json.loads(Path(f'evidence/m12-k734r2/{a}-installed-state-audit.json').read_text())
assert (root/'identity/machine-id').read_text().strip()==old['machine_id']
assert hashlib.sha256((root/'identity/shadow').read_bytes()).hexdigest()==old['shadow_sha256']
tree={}
for p in sorted((root/'zuno-user').rglob('*')):
 s=p.lstat();v={'mode':stat.S_IMODE(s.st_mode),'uid':s.st_uid,'gid':s.st_gid,'type':'file' if p.is_file() else 'directory' if p.is_dir() else 'other'}
 if p.is_file():v['sha256']=hashlib.sha256(p.read_bytes()).hexdigest()
 tree[str(p.relative_to(root/'zuno-user'))]=v
for n,v in old['user_tree'].items():assert tree[n]==v,('baseline changed',n)
extras=set(tree)-set(old['user_tree']);trash=[n for n in extras if n.startswith('.Trash/') and n.endswith('-m13-trash.txt')];assert len(trash)==1,trash
expected={'.recent-files':b'ZREC1\x01'+len(b'm13-renamed.txt').to_bytes(2,'little')+b'm13-renamed.txt','m13-renamed.txt':b'M13 reliability persistence','m13-pressure.txt':b'Saved under memory pressure',trash[0]:b'Temporary M13 note'}
assert extras==set(expected)|{'.Trash'},extras
for n,b in expected.items():
 p=root/'zuno-user'/n;assert p.read_bytes()==b;assert tree[n]['mode']==0o600 and tree[n]['uid']==996
assert tree['.Trash']['mode']==0o700 and tree['.Trash']['uid']==996
assert not list((root/'inbox').iterdir()),'QA observer persisted'
r={'result':'verified','arch':a,'machine_id':old['machine_id'],'identity_and_all_baseline_user_entries_unchanged':True,'baseline_entries':len(old['user_tree']),'new_files_and_trash_exact':True,'observer_not_persisted':True,'user_tree':tree}
(E/f'{a}-state-audit.json').write_text(json.dumps(r,indent=2)+'\n');print('M13_STATE_AUDIT_PASS',a)
