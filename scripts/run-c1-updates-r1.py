from pathlib import Path
import subprocess,tempfile,time,json,sys,hashlib,socket,re,base64
from test_graphics import QMP
from test_desktop import chord
from m110_screenshot import png
arch=sys.argv[1];case='updates';assert arch in ['arm64','amd64'];arm=arch=='arm64';E=Path('evidence/c1-r1');D=Path('build/c1-r2-'+arch).resolve();image=D/'trust.img';log=E/(arch+'-'+case+'.serial.log');assert not log.exists();keys=json.loads(Path('config/c1-credentials.local.json').read_text())[arch]
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
with tempfile.TemporaryDirectory(prefix='abcut-') as td:
 t=Path(td);cmd=['qemu-system-aarch64' if arm else 'qemu-system-x86_64','-machine','virt' if arm else 'q35','-accel','hvf' if arm else 'tcg','-cpu','host' if arm else 'max','-m','1024','-smp','2','-display','none','-serial','stdio','-qmp',f'unix:{t}/qmp,server=on,wait=off','-nic','none','-vga','none','-device','virtio-gpu-pci,xres=1024,yres=768','-device','qemu-xhci','-device','usb-kbd','-device','usb-tablet','-drive',f'file={image},format=raw,if=virtio,cache=writeback','-fsdev',f'local,id=bundles,path={D}/bundles,security_model=none,readonly=on','-device','virtio-9p-pci,fsdev=bundles,mount_tag=abbundles','-device','virtio-serial-pci','-chardev',f'socket,id=test,path={t}/test,server=on,wait=off','-device','virtserialport,chardev=test,name=org.zunoos.abqa','-object','rng-random,id=rng,filename=/dev/urandom','-device','virtio-rng-pci,rng=rng']
 if arm:
  v=t/'vars.fd';subprocess.run(['cp','-c','/opt/homebrew/share/qemu/edk2-arm-vars.fd',str(v)],check=True);cmd+=['-drive','if=pflash,unit=0,format=raw,readonly=on,file=/opt/homebrew/share/qemu/edk2-aarch64-code.fd','-drive',f'if=pflash,unit=1,format=raw,file={v}']
 p=q=port=None;sent=0;steps=[];snapshots={}
 def text():return log.read_text(errors='replace')
 def pump():
  global sent
  s=text();n=s.count('Enter passphrase for ')
  if n>sent:
   assert n==sent+1
   p.stdin.write((keys['recovery' if sent%2 else 'disk']+'\n').encode());p.stdin.flush();sent=n
 def wait(marker,count=1,seconds=240):
  end=time.monotonic()+seconds
  while text().count(marker)<count:
   assert p.poll() is None and time.monotonic()<end and 'C1_AGENT_EXIT=1' not in text(),marker;pump();time.sleep(.1)
 def send(s):port.sendall((s+'\n').encode())
 def action(marker,fn,seconds=240):n=text().count(marker);fn();wait(marker,n+1,seconds)
 def typing(s):
  for c in s:
   if c.isupper():chord(q,'shift',c.lower())
   else:q.key({' ':'spc','.':'dot','-':'minus'}.get(c,c))
 def shot(label):
  time.sleep(1);f=E/f'{arch}-{case}-{label}.ppm';q.execute('screendump',{'filename':str(f.resolve())});png(f,f.with_suffix('.png'),(1024,768));f.unlink()
 def login():
  n=text().count('ZUNO_M110 UNLOCKED');typing('M12LoginPassword42');action('AUTH_DENIED',lambda:q.key('ret'));q.key('esc');typing(keys['login']);action('LOGIN_ACTIVE',lambda:q.key('ret'));wait('ZUNO_M110 UNLOCKED',n+1)
  end=time.monotonic()+30
  while text().rfind('ZUNO_A22 FADE_IN_COMPLETE')<text().rfind('ZUNO_M110 UNLOCKED'):assert time.monotonic()<end;time.sleep(.1)
 def gui(label):
  login();action('ZUNO_DESKTOP PAGE id=1',lambda:chord(q,'ctrl','1'));chord(q,'ctrl','f');typing('a32-persistence.txt');wait('matches=1');q.key('ret');action('DOCUMENT_OPEN bytes=16',lambda:q.key('ret'));shot(label)
  q.key('esc');q.key('esc');action('LOCK_MAPPED',lambda:chord(q,'meta_l','l'));typing('wrong123');action('AUTH_DENIED',lambda:q.key('ret'));q.key('esc');n=text().count('ZUNO_M110 UNLOCKED');typing(keys['login']);action('LOGIN_ACTIVE',lambda:q.key('ret'));wait('ZUNO_M110 UNLOCKED',n+1)
  end=time.monotonic()+30
  while text().rfind('ZUNO_A22 FADE_IN_COMPLETE')<text().rfind('ZUNO_M110 UNLOCKED'):assert time.monotonic()<end;time.sleep(.1)
  n=text().count('GREETER_FRAME');chord(q,'alt','f');q.key('end');action('SESSION_LOGOUT',lambda:q.key('ret'));wait('GREETER_FRAME',n+1);wait('CLEANUP_COMPLETE')
 def checkpoint(label):
  action('C1_CHECK_END',lambda:send('CHECK'))
  start=len(text());action('C1_SNAP_END',lambda:send('SNAP'));s=text()[start:];rows={}
  for kind,mode,uid,gid,h,name in re.findall(r'AB_TREE (file|directory|other) (\d+) (\d+) (\d+) ([0-9a-f]{64}|-) ([A-Za-z0-9+/=]+)',s):rows[base64.b64decode(name).decode()]={'kind':kind,'mode':int(mode,8),'uid':int(uid),'gid':int(gid),'sha256':h}
  assert rows and set(rows)=={'a32-persistence.txt','.recent-files'};snapshots[label]=rows
  if len(snapshots)>1:assert rows==next(iter(snapshots.values())),'user tree changed'
 def boot(expected,previous=0,seconds=1200):
  wait('C1_AGENT_READY slot='+expected,previous+1,seconds);assert 'AB_PRIVACY_FAILED' not in text();steps.append('healthy '+expected)
 try:
  with log.open('xb') as out:
   p=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=out,stderr=out);end=time.monotonic()+60
   while not (t/'qmp').exists():assert p.poll() is None and time.monotonic()<end;time.sleep(.1)
   q=QMP(t/'qmp');port=socket.socket(socket.AF_UNIX);port.connect(str(t/'test'));boot('A');checkpoint('initial-A');gui('initial-note')
   begin=len(text());action('C1_ADMISSION_END',lambda:send('ADMISSION'),seconds=7200);admission=text()[begin:]
   rows=re.findall(r'C1_CASE (\S+) exit=(\d+) receipt=([0-9a-f]{32}) A failed',admission);assert len(rows)==9 and len({x[2] for x in rows})==9 and all(x[1]=='1' for x in rows)
   assert 'C1_WORKER_LOSS_PASS' in admission and 'concurrent_refused=1 pending_not_ready=1' in admission and 'C1_PATH_REFUSED' in admission and 'C1_CONFIG_SHADOW_REFUSED' in admission
   assert admission.count('TRUST_REFUSED inactive_slot_untouched=1')==9 and 'TRUST_VERIFIED' not in admission
   before={p:h for h,p in re.findall(r'C1_BEFORE ([0-9a-f]{64}) (\S+)',admission)};after={p:h for h,p in re.findall(r'C1_AFTER ([0-9a-f]{64}) (\S+)',admission)};assert len(before)==3 and before==after
   loss=re.search(r'C1_WORKER_LOSS_PASS receipt=([0-9a-f]{32}) A pending',admission).group(1);setup=json.loads((E/(arch+'-QA-prepared.json')).read_text());assert loss!=setup['synthetic_stale_ready_request'] and loss not in [r[2] for r in rows]
   (E/(arch+'-admission.json')).write_text(json.dumps({'result':'verified worker trust admission/refusal and loss/concurrency','negative_cases':[{'name':n,'exit':int(c),'failed_request':r} for n,c,r in rows],'loss_request':loss,'synthetic_prior_ready_is_QA_fault_fixture':True,'concurrent_request_refused_without_receipt_change':True,'pending_never_reported_ready':True,'worker_main_SIGKILL_and_control_group_cleanup':True,'before':before,'after':after,'slot_and_activation_unchanged':True,'config_shadow_refused':True},indent=2)+'\n')
   checkpoint('after-admission');send('UPDATE');boot('B',seconds=3600);checkpoint('healthy-B');gui('healthy-B-note')
   n=text().count('C1_AGENT_READY slot=B');send('BADHEALTH');wait('HEALTH_FAILED slot=A version=1.2.0',seconds=3600);boot('B',n,seconds=3600);checkpoint('automatic-fallback-B');gui('fallback-B-note')
   n=text().count('C1_AGENT_READY slot=A');send('UPDATE');boot('A',n,seconds=3600);checkpoint('fresh-retry-A');gui('retry-A-note')
   n=text().count('C1_AGENT_READY slot=A');send('REBOOT');boot('A',n);checkpoint('final-reboot-A');gui('final-A-note')
   send('POWEROFF');p.wait(timeout=180);assert p.returncode==0
  s=text();assert all(v not in s for v in keys.values())
  assert 'reboot: Power down' in s and s.count('HEALTH_FAILED slot=A version=1.2.0')==1 and 'HEALTHY slot=A version=1.2.0' not in s;image_sha=None
  for bad in ['status=11/SEGV','CLEANUP_FAILED','SESSION_END clean=0','BUG:']:assert bad not in s
  (E/(arch+'-'+case+'-runtime.json')).write_text(json.dumps({'result':'verified','arch':arch,'case':case,'command':cmd,'steps':steps,'unlock_prompts':sent,'user_tree_snapshots':snapshots,'serial_sha256':sha(log),'controller_sha256':sha(Path(__file__)),'secrets_not_logged':True,'actual_worker_install_refusals':9,'actual_worker_trusted_installs':3,'failed_health_fallback':True,'fresh_retry':True,'clean_shutdown':True,'actual_VM_stop':False,'physical_power_loss':False,'cut_image_sha256':image_sha,'boundary':'integrated worker admission; real update, failed-health fallback and fresh retry','test_fdatasync_before_stop':False,'QA_sync_before_stop':False},indent=2)+'\n');print('C1_UPDATER_RUNTIME_PASS',arch,case,flush=True)
 finally:
  if p and p.poll() is None:
   if q:
    try:q.execute('system_powerdown');p.wait(timeout=30)
    except Exception:pass
   if p.poll() is None:p.terminate();p.wait(timeout=15)
  if port:port.close()
  if q:q.close()
