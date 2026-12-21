from pathlib import Path
import sys,json,hashlib,stat,re
root=Path(sys.argv[1]);arch,case=sys.argv[2:];E=Path('evidence/a2.2-r10')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def tree(base):
 result={}
 if not base.exists():return result
 for p in sorted(base.rglob('*')):
  st=p.lstat();row={'mode':stat.S_IMODE(st.st_mode),'uid':st.st_uid,'gid':st.st_gid,'type':'file' if stat.S_ISREG(st.st_mode) else 'directory' if stat.S_ISDIR(st.st_mode) else 'other'}
  if stat.S_ISREG(st.st_mode):assert st.st_nlink==1;row['sha256']=sha(p)
  elif stat.S_ISLNK(st.st_mode):row['target']=str(p.readlink())
  result[str(p.relative_to(base))]=row
 return result
ident=root/'identity';mid=(ident/'machine-id').read_text().strip();assert len(mid)==32 and all(c in '0123456789abcdef' for c in mid)
install=(root/'installation-complete').read_text();assert 'arch='+arch in install and 'machine-id='+mid in install
shadow=(ident/'shadow').read_text();accounts={l.split(':')[0]:l.split(':')[1] for l in shadow.splitlines()};assert accounts['root'].startswith(('!','*')) and accounts['zuno'].startswith('$')
st=(ident/'shadow').stat();assert st.st_uid==0 and stat.S_IMODE(st.st_mode)==0o600
user=root/'zuno-user';st=user.stat();assert st.st_uid==996 and stat.S_IMODE(st.st_mode)==0o700
assert (user/'m12-private.txt').read_bytes()=='M12 encrypted persistence café\n'.encode()
assert (user/'update-persistence.txt').read_bytes()==b'This native user file must survive updates and fallback.\n'
assert not (root/'initial-shadow').exists() and not (root/'initial-passwd').exists()
rows=tree(user);app=tree(root/'zuno-app');identity=tree(ident)
counter_path=root/'zuno-app/state';counter_text=counter_path.read_text() if counter_path.exists() else '0\n';assert re.fullmatch(r'\d+\n',counter_text);counter=int(counter_text);assert counter<=1000000
prefs={n:(user/n).read_bytes().hex() for n in ['.recent-files','.keyboard-layout','.appearance','.color-scheme','.wallpaper'] if (user/n).is_file()}
result={'result':'verified','arch':arch,'case':case,'machine_id':mid,'shadow_sha256':sha(ident/'shadow'),'identity':identity,'user_tree':rows,'app_tree':app,'preference_hex':prefs,'read_only_decrypted_audit':True,'app_open_counter':counter,'auditor':'scripts/audit-a22-state-r3.py'}
if case=='installed':
 old=json.loads(Path('evidence/m12-k734r2',arch+'-installed-state-audit.json').read_text())
 assert rows==old['user_tree'],'factory user data differs from retained baseline'
 assert mid==old['machine_id'] and result['shadow_sha256']==old['shadow_sha256']
else:
 base=json.loads((E/(arch+'-installed-state-audit.json')).read_text());assert identity==base['identity'] and mid==base['machine_id']  ,'identity changed'
 expected=dict(base['user_tree']);gid=expected['m12-private.txt']['gid']
 logs=[Path('evidence/a2.2-r8')/(arch+'-'+m+'.serial.log') for m in ['normal','cold']] if case=='normal' else [E/(arch+'-diagnostic.serial.log')]
 opens=[]
 for logfile in logs:
  for line in logfile.read_text(errors='replace').splitlines():
   if 'agent.sh[' in line:continue
   m=re.search(r'ZUNO_M5 FILE_READ opened=(\d+) bytes=\d+ readonly=1 fd_closed=1',line)
   if m:opens.append(int(m[1]))
 initial=base.get('app_open_counter',0);assert opens==list(range(initial+1,initial+len(opens)+1)),opens
 assert len(opens)==(2 if case=='normal' else 1)
 assert counter==initial+len(opens),'application open counter did not persist'
 expected_app=dict(base['app_tree']);expected_app['state']={'type':'file','mode':0o600,'uid':993,'gid':gid,'sha256':hashlib.sha256((str(counter)+'\n').encode()).hexdigest()}
 assert app==expected_app,'unexpected app data outside verified open counter'

 def row(value):return {'type':'file','mode':0o600,'uid':996,'gid':gid,'sha256':hashlib.sha256(value).hexdigest()}
 if '.keyboard-layout' not in expected and '.keyboard-layout' in rows:
  assert (user/'.keyboard-layout').read_bytes()==b'0';expected['.keyboard-layout']=row(b'0')
 if case=='normal':
  name=b'a22-persistence.txt';value=b'A22 saved safely';assert (user/name.decode()).read_bytes()==value;expected[name.decode()]=row(value)
  if '.recent-files' in rows:
   old=bytes.fromhex(base['preference_hex'].get('.recent-files',''));names=[]
   if old:
    assert old[:5]==b'ZREC1';pos=6
    for _ in range(old[5]):n=int.from_bytes(old[pos:pos+2],'little');pos+=2;names.append(old[pos:pos+n]);pos+=n
    assert pos==len(old)
   names=[name]+[v for v in names if v!=name][:11];recent=b'ZREC1'+bytes([len(names)])+b''.join(len(n).to_bytes(2,'little')+n for n in names)
   assert (user/'.recent-files').read_bytes()==recent;expected['.recent-files']=row(recent)
  assert not (root/'qa-tools').exists(),'ordinary boot must not leave QA tools'
 else:
  assert case=='diagnostic-r3'
  assert not (root/'qa-tools').exists() or not list((root/'qa-tools').iterdir()),'QA payload leaked to persistent state'
 assert rows==expected,{'unexpected_or_changed':[n for n in rows if rows.get(n)!=expected.get(n)],'missing':list(expected.keys()-rows.keys())}
 assert not (root/'inbox').exists() or not list((root/'inbox').iterdir())
 assert not (root/'rauc/update-receipt').exists()
(E/(arch+'-'+case+'-state-audit.json')).write_text(json.dumps(result,indent=2)+'\n');print('A22_STOPPED_STATE_PASS',arch,case)
