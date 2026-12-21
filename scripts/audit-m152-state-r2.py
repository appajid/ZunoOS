#!/usr/bin/env python3
"""Independent read-only Linux audit of the decrypted stopped installation."""
from pathlib import Path
import sys,json,hashlib,stat,subprocess
from m152_report_audit_r2 import exports
root=Path(sys.argv[1]);arch,case=sys.argv[2:];E=Path('evidence/m15.2-r1');ident=root/'identity';uid=(root/'installation-complete').read_text();mid=(ident/'machine-id').read_text().strip();assert len(mid)==32 and all(c in '0123456789abcdef' for c in mid)
assert 'arch='+arch in uid and 'machine-id='+mid in uid
shadow=(ident/'shadow').read_text();rows={l.split(':')[0]:l.split(':')[1] for l in shadow.splitlines()};assert rows['root'].startswith(('!','*'));assert rows['zuno'] not in ['','!','*'] and rows['zuno'].startswith('$');assert 'ZunoTest42' not in shadow
assert (ident/'shadow').stat().st_uid==0 and stat.S_IMODE((ident/'shadow').stat().st_mode)==0o600
note=root/'zuno-user/m12-private.txt';expected='M12 encrypted persistence café\n'.encode();assert note.read_bytes()==expected and note.stat().st_uid==996 and stat.S_IMODE(note.stat().st_mode)==0o600
assert (root/'zuno-user/update-persistence.txt').read_bytes()==b'This native user file must survive updates and fallback.\n'
assert not (root/'initial-shadow').exists() and not (root/'initial-passwd').exists() and not (root/'etc').exists()
tree={}
for p in sorted((root/'zuno-user').rglob('*')):
 st=p.lstat();row={'mode':stat.S_IMODE(st.st_mode),'uid':st.st_uid,'gid':st.st_gid,'type':'file' if p.is_file() else 'directory' if p.is_dir() else 'other'}
 if p.is_file():row['sha256']=hashlib.sha256(p.read_bytes()).hexdigest()
 tree[str(p.relative_to(root/'zuno-user'))]=row
if case=='normal-gallery-supported':
 base=json.loads(Path(f'evidence/m12-k734r2/{arch}-installed-state-audit.json').read_text())['user_tree'];wanted=dict(base);gid=base['m12-private.txt']['gid']
 filename=b'compose-note.txt';recent=b'ZREC1'+bytes([1])+len(filename).to_bytes(2,'little')+filename
 for name,value in [('.wallpaper',b'9'),('.color-scheme',b'1'),('.keyboard-layout',b'0'),('compose-note.txt','é'.encode()),('.recent-files',recent)]:
  p=root/'zuno-user'/name;st=p.lstat();assert stat.S_ISREG(st.st_mode) and st.st_nlink==1 and st.st_uid==996 and stat.S_IMODE(st.st_mode)==0o600 and p.read_bytes()==value
  wanted[name]={'type':'file','mode':0o600,'uid':996,'gid':gid,'sha256':hashlib.sha256(value).hexdigest()}
 assert tree==wanted,'supported desktop gallery/Compose case must change only exact preferences/note/history'
 result={'result':'verified','scope':'read-only supported desktop gallery and real Compose exact bytes','user_tree':tree,'machine_id':mid,'shadow_sha256':hashlib.sha256((ident/'shadow').read_bytes()).hexdigest(),'compose_note_hex':(root/'zuno-user/compose-note.txt').read_bytes().hex(),'read_only_decrypted_audit':True}
 (E/f'{arch}-{case}-state-audit.json').write_text(json.dumps(result,indent=2)+'\n');print('M151_MINIMUM_COMPOSE_STATE_PASS',arch);raise SystemExit(0)
logical=case.removesuffix('-r2').removesuffix('-r3')
export_rows=exports(root,arch,case,E)
if case.startswith('normal-'):
 for name in ['.appearance','.color-scheme']:
  p=root/'zuno-user'/name;st=p.stat();value=b'0' if case=='normal-flag' else b'1'
  assert p.read_bytes()==value and st.st_uid==996 and stat.S_IMODE(st.st_mode)==0o600
  export_rows[name]=tree[name]

if case.startswith('normal-'):
 for name,value in [('.keyboard-layout',b'0'),('.wallpaper',b'3' if case=='normal-flag' else b'9')]:
  p=root/'zuno-user'/name;st=p.lstat();assert stat.S_ISREG(st.st_mode) and st.st_nlink==1 and st.st_uid==996 and stat.S_IMODE(st.st_mode)==0o600 and p.read_bytes()==value
  export_rows[name]=tree[name]

if logical in ['update','badboot','signature-rejected']:
 expected_tree=json.loads((E/f'{arch}-{case}-user-before.json').read_text());expected_tree.update(export_rows);assert tree==expected_tree,'user tree changed across update/rollback'
 assert (root/'zuno-user/m12-user-note.txt').read_bytes()==b'Created before signed update'
if case.startswith('normal-'):
 assert not (root/'qa-tools').exists() and not list((root/'inbox').iterdir())
 p=root/'zuno-user/m1410-normal-note.txt';assert p.read_bytes()==b'saved without test agent' and p.stat().st_uid==996 and stat.S_IMODE(p.stat().st_mode)==0o600
if logical not in ['update','badboot','signature-rejected']:
 expected_tree=dict(json.loads(Path(f'evidence/m12-k734r2/{arch}-installed-state-audit.json').read_text())['user_tree']);expected_tree.update(export_rows)
 if case.startswith('normal-'):
  expected_tree['m1410-normal-note.txt']={'type':'file','mode':0o600,'uid':996,'gid':expected_tree['m12-private.txt']['gid'],'sha256':hashlib.sha256(b'saved without test agent').hexdigest()}
 assert tree==expected_tree,'unexpected native user data'
receipt = root/'rauc/update-receipt'
if logical in ['update','badboot','signature-rejected']:
 text=receipt.read_text();parts=text.split();assert len(parts)==3
 assert len(parts[0])==32 and all(c in '0123456789abcdef' for c in parts[0])
 assert parts[1]=='A'
 assert parts[2]==('pending' if logical=='badboot' else 'failed' if logical=='signature-rejected' else 'ready')
 assert receipt.stat().st_uid==0 and stat.S_IMODE(receipt.stat().st_mode)==0o600
 assert not (root/'rauc/local-candidate.raucb').exists(), 'terminal candidate not cleaned'
else:assert not receipt.exists()
result={'user_tree':tree,'result':'verified','arch':arch,'case':case,'machine_id':mid,'shadow_sha256':hashlib.sha256((ident/'shadow').read_bytes()).hexdigest(),'private_note_sha256':hashlib.sha256(expected).hexdigest(),'root_locked':True,'mode_uid_verified':True,'provisioning_seed_credentials_removed':True,'read_only_decrypted_audit':True}
(E/f'{arch}-{case}-state-audit.json').write_text(json.dumps(result,indent=2)+'\n');print('M12_STATE_AUDIT_PASS',arch,case,mid)
