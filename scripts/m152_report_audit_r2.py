from pathlib import Path
import re,hashlib,stat,json

def expected_report(E,arch,case):
 s=(E/f'{arch}-{case}.serial.log').read_text(errors='replace');m=re.search(r'ZUNO_M148 SYSTEM_SNAPSHOT valid=1 arch=(\S+) kernel=(\S+) version=(\S+) slot=(\S+) update=(\S+) source=(\S+) total=(\d+) available=(\d+)',s);assert m
 a,k,v,slot,u,source,total,available=m.groups();assert a==('aarch64' if arch=='arm64' else 'x86_64') and k=='7.3.4-zuno-m12'
 text=f'ZunoOS System report\nProfile: M14.10\nArchitecture: {a}\nKernel: {k}\nSystem version: {v}\nBooted slot: {slot}\nMemory total (KiB): {total}\nMemory available (KiB): {available}\nLast update request: {u}\nRequest source slot: {source}\n\nValues from the last manual System refresh. Memory is a snapshot.\nThe last update request is not restart approval.\n'
 assert len(text.encode())<=2048
 return text.encode()

def exports(root,arch,case,E):
 folder=Path(root)/'zuno-user';p=folder/'system-report-001.txt';s=p.lstat();assert stat.S_ISREG(s.st_mode) and stat.S_IMODE(s.st_mode)==0o600 and s.st_uid==996
 data=expected_report(E,arch,case);assert p.read_bytes()==data
 assert [q.name for q in folder.glob('system-report-*.txt')]==['system-report-001.txt']
 for secret in ['M12UserUnlockPassword','M12LoginPassword42','M12RecoveryFixtureOnly','private unsaved','machine-id','request ID:','ssid=','secret=']:assert secret.encode() not in data
 paths=[p.name]+(['m1410-normal-note.txt'] if case.removesuffix('-r2')=='normal-plain' else [])
 recent=b'ZREC1'+bytes([len(paths)])+b''.join(len(n).to_bytes(2,'little')+n.encode() for n in paths);q=folder/'.recent-files';s=q.lstat();assert stat.S_ISREG(s.st_mode) and stat.S_IMODE(s.st_mode)==0o600 and s.st_uid==996 and q.read_bytes()==recent
 rows={}
 for f in [p,q]:
  s=f.stat();rows[f.name]={'type':'file','mode':stat.S_IMODE(s.st_mode),'uid':s.st_uid,'gid':s.st_gid,'sha256':hashlib.sha256(f.read_bytes()).hexdigest()}
 (E/f'{arch}-{case}-report-audit.json').write_text(json.dumps({'result':'verified','bytes':len(data),'files':rows,'source_snapshot':'first manual snapshot before export','privacy':'whitelisted data only; exact content and no secrets/IDs','cold_persistence':case.removesuffix('-r2')=='normal-plain'},indent=2)+'\n')
 return rows
