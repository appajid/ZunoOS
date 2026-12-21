from pathlib import Path
import json,hashlib,copy,stat
E=Path('evidence/a2.2-r10')
def read(p):return json.loads(Path(p).read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert read(E/'runtime-matrix.json')['result'].startswith('verified runtime')
assert read(E/'compiler-shutdown-final-audits.json')['root_readonly'] and 'No errors' in (E/'compiler-container-check-final-audits.txt').read_text()
assert read(E/'compiler-cleanup-final-audits.json')['loops_detached']
master=read(E/'master-artifacts.json');assert master['result']=='verified';profiles={};sources={}
for a in ['arm64','amd64']:
 root=read(Path('evidence/a2.2-r8')/(a+'-root-audit.json'));assert root['result']=='verified' and root['all_unlisted_content_and_metadata_identical']
 assert master['artifacts'][a]['root_sha256']==root['root_sha256'] and master['artifacts'][a]['complete_read']
 for case in ['normal','diagnostic-r3']:assert read(E/(a+'-'+case+'-root-readback.json'))['root_sha256']==root['root_sha256']
 states={case:read(E/(a+'-'+case+'-state-audit.json')) for case in ['installed','normal','diagnostic-r3']}
 assert all(v['result']=='verified' and v['read_only_decrypted_audit'] for v in states.values())
 assert [states[c]['app_open_counter'] for c in ['installed','normal','diagnostic-r3']]==[0,2,1]
 def gpt(case):
  t=copy.deepcopy(read(E/(a+'-'+case+'-gpt.json'))['partitiontable']);t.pop('device',None)
  for p in t['partitions']:p.pop('node',None)
  return t
 assert gpt('installed')==gpt('normal')==gpt('diagnostic-r3')
 assert read(E/(a+'-installed-luks-metadata.json'))==read(E/(a+'-normal-luks-metadata.json'))==read(E/(a+'-diagnostic-r3-luks-metadata.json'))
 for case in ['normal','diagnostic-r3']:
  text=(E/(a+'-'+case+'-grubenv.txt')).read_text();assert 'ORDER=A B' in text and 'A_OK=1' in text and 'A_TRY=0' in text
 for src,name in [('hardware-native','hardware-native'),('auth/session','session'),('controls','controls'),('desktop-runtime','desktop-runtime')]:
  for p in Path(src).rglob('*'):
   if p.is_file() and 'target' not in p.relative_to(src).parts:
    q=E/('frozen-sdk-'+a)/'r10'/name/p.relative_to(src);assert q.read_bytes()==p.read_bytes(),str(p);sources[str(p)]=sha(p)
 assert read(Path('evidence/a2.2-r8')/(a+'-compositor-sources.json'))['only_changed']==['desktop-shell/shell.c']
 assert read(Path('evidence/a2.2-r4')/(a+'-canonical-baseline.json'))['result']=='verified'
 assert not Path('app-runtime/src/session_admission.rs').exists() and Path('app-runtime/src/main.rs').read_bytes()==Path('evidence/a2.2-r1/source-before/app-main.rs').read_bytes()
 test=Path('evidence/a2.2-r8',a+'-activation-tests-r3.log').read_text();assert 'A22_ACTIVATION_OLD_CONTRACT_FAILURES_CONFIRMED' in test and 'A22_ACTIVATION_NULL_AND_ORDINARY_CASES_PASS' in test
 b=Path('build/a22-native-r12-'+a);binaries={p.name:{'bytes':p.stat().st_size,'sha256':sha(p)} for p in b.iterdir()};assert set(binaries)=={'zuno-settings','session-owner','session-resources','zuno-controls','zuno-app-runtime','desktop-shell.so'}
 for n in ['session-owner','session-resources']:assert binaries[n]['bytes']<=65536
 before=Path('build/m152-r1-'+a+'/root-v1.squashfs');after=Path('build/a22-r8-'+a+'/root-v1.squashfs');assert sha(after)==root['root_sha256'] and sha(before)==root['old_root_sha256'];growth=after.stat().st_size-before.stat().st_size;assert growth<=2097152
 profiles[a]={'root_sha256':root['root_sha256'],'root_bytes':after.stat().st_size,'root_growth_bytes':growth,'unlisted_entries_unchanged':root['unchanged_entries'],'native':binaries,'state_audits':{c:str(E/(a+'-'+c+'-state-audit.json')) for c in states},'master':master['artifacts'][a]}
assert read('evidence/a2.2-r8/elf-audit.json')['result']=='verified'
assert 'KillMode=mixed' in Path('config/session-owner/zuno-login@.service').read_text()
sources['config/session-owner/zuno-login@.service']=sha('config/session-owner/zuno-login@.service');sources['compositor/patch-activation-a22-r2.py']=sha('compositor/patch-activation-a22-r2.py')
(E/'core-verification.json').write_text(json.dumps({'result':'verified bounded core','date':'2026-11-20','profiles':profiles,'source_sha256':sources,'runtime':read(E/'runtime-matrix.json'),'physical_ARM64':'pending','USB':'unchanged','full_A2':'open','Alpha_Beta_approved':False},indent=2)+'\n');print('A22_CORE_VERIFIED')
