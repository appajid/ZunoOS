from pathlib import Path
import sys,json,hashlib,stat
from m149_state import snapshot
root,a,c=sys.argv[1:];E=Path('evidence/m14.9-r1');r=snapshot(root);before=json.loads((E/f'{a}-{c}-before-state.json').read_text())
for k in set(r)-{'user_tree'}:assert r[k]==before[k],k
expected=dict(before['user_tree']);contents=b'ZunoOS ordinary slot persistence' if c=='candidate' else b'ZunoOS fallback persistence';p=Path(root)/'zuno-user/m149-persistence.txt';s=p.stat();assert p.read_bytes()==contents and s.st_uid==996 and stat.S_IMODE(s.st_mode)==0o600
expected['m149-persistence.txt']={'type':'file','mode':0o600,'uid':996,'gid':before['user_tree']['m12-private.txt']['gid'],'sha256':hashlib.sha256(contents).hexdigest()}
# Native preview writes exactly one bounded recent-file record; no user file is exempted.
assert '.recent-files' not in before['user_tree']
recent=b'ZREC1'+bytes([1])+len('m149-persistence.txt').to_bytes(2,'little')+b'm149-persistence.txt'
p=Path(root)/'zuno-user/.recent-files';s=p.stat()
assert p.read_bytes()==recent and s.st_uid==996 and stat.S_IMODE(s.st_mode)==0o600
expected['.recent-files']={'type':'file','mode':0o600,'uid':996,'gid':before['user_tree']['m12-private.txt']['gid'],'sha256':hashlib.sha256(recent).hexdigest()}
assert r['user_tree']==expected,'inherited files changed or missing/unexpected native data'

r.update(result='verified',scope='read-only decrypted final state after explicit ordinary reboot chain',arch=a,case=c)
(E/f'{a}-{c}-state-audit.json').write_text(json.dumps(r,indent=2)+'\n');print('M149_STATE_VERIFIED',a,c)
