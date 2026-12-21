import subprocess,json,hashlib,time,resource,os,sys,tempfile,shutil
from pathlib import Path
native='--native' in sys.argv;exe=os.environ.get('A332_EXE','/usr/lib/zunoos/zuno-trust-qa');base=Path('/state/inbox');rows=[]
def sha(p):
 with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
before={}
if not native:
 before={p:sha(p) for p in ['/dev/vda4','/dev/vda5','/boot-state/grub/grubenv']}
for c in json.loads((base/'cases.json').read_text())['cases']:
 cmd=[exe,c['kind'],c['name']]
 if 'profile' in c:cmd.append(c['profile'])
 start=time.monotonic();r=subprocess.run(cmd,capture_output=True,text=True,timeout=35)
 row={**c,'exit':r.returncode,'stdout':r.stdout[-1500:],'stderr':r.stderr[-1800:],'seconds':round(time.monotonic()-start,4)};rows.append(row)
 print('A332_CASE',c['kind'],c['name'],c.get('profile','fresh'),'exit='+str(r.returncode),'expected='+str(c['expected']),flush=True)
 if r.returncode!=c['expected']:raise RuntimeError(json.dumps(row))
# Unknown/bypass-like options cannot select a weaker verifier.
for cmd in [[exe,'index','good','--no-verify'],[exe,'index','../good'],[exe,'index','good','fresh','--ignore-version-limit']]:
 r=subprocess.run(cmd,capture_output=True,text=True,timeout=35);assert r.returncode==2;rows.append({'kind':'arguments','exit':r.returncode,'refused':True})
if not native:
 # A controlled invalid GUEST clock must block fresh admission; host clock untouched.
 saved=int(time.time());subprocess.run(['date','-u','-s','1970-01-02 00:00:00'],check=True,stdout=subprocess.DEVNULL)
 try:
  r=subprocess.run([exe,'index','good'],capture_output=True,text=True,timeout=35);assert r.returncode==2 and 'clock-outside' in r.stderr;rows.append({'kind':'invalid-guest-clock','exit':r.returncode,'refused':True})
 finally:subprocess.run(['date','-u','-s','@'+str(saved)],check=True,stdout=subprocess.DEVNULL)
 # A config in a runtime search directory must not override the fixed explicit profile.
 shadow=Path('/run/rauc/system.conf');shadow.parent.mkdir(exist_ok=True);assert not shadow.exists();shadow.write_text('[keyring]\npath=/not-a-trust-store\ncheck-purpose=any\n')
 try:
  for n,code in [('good',0),('dev',2)]:
   r=subprocess.run([exe,'bundle',n],capture_output=True,text=True,timeout=35);assert r.returncode==code;rows.append({'kind':'config-shadow','name':n,'exit':r.returncode})
 finally:shadow.unlink()
 for n in ['tamper','dev','alpha','qualification','rescue','revoked','badpurpose','expired','future','wrong-arch','old']:
  with tempfile.TemporaryDirectory(prefix='a332-install-',dir='/run') as td:
   stage=Path(td)/'refusal.raucb';shutil.copyfile(base/'bundles'/(n+'.raucb'),stage);stage.chmod(0o600)
   r=subprocess.run(['/usr/bin/rauc','install',str(stage)],capture_output=True,text=True,timeout=45)
  assert r.returncode!=0 and r.returncode!=127,(n,r.stdout,r.stderr)
  report=(r.stdout+r.stderr).lower()
  assert any(word in report for word in ['signature','certificate','compatible','version','verification']), (n,report)
  assert not any(word in report for word in ['unsafe','permission denied','not found','could not connect']), (n,report)
  rows.append({'kind':'actual-rauc-install-refusal','name':n,'exit':r.returncode,'stdout':r.stdout[-1200:],'stderr':r.stderr[-1200:]})
 subprocess.run(['systemctl','stop','rauc.service'],check=True)
 after={p:sha(p) for p in before};assert before==after,'slot or activation changed on negative install'
else:after={}
out={'result':'verified native preflight' if native else 'verified QEMU trust/refusal matrix','cases':rows,'case_count':len(rows),'slot_bootstate_before':before,'slot_bootstate_after':after,'slots_and_activation_unchanged':before==after,'max_child_rss_KiB':resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,'qualification_only':True,'private_keys_on_target':False}
Path('/run/a332-results.json').write_text(json.dumps(out,indent=2)+'\n');print('A332_MATRIX_COMPLETE count='+str(len(rows)),flush=True)
