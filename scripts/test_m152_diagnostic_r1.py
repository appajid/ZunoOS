#!/usr/bin/env python3
"""Real firmware -> GRUB -> encrypted state -> native desktop -> signed update."""
import os,sys,json,re,base64,subprocess,tempfile,time,socket,hashlib,threading,fcntl
from pathlib import Path
from test_graphics import QMP
from test_desktop import chord
from m110_screenshot import png
arch,case=sys.argv[1:];assert arch in ['arm64','amd64'] and case in ['user','recovery','wrong','update','badboot'];arm=arch=='arm64';D=Path(f'build/m152-r1-{arch}').resolve();E=Path('evidence/m15.2-r1');image_name=os.environ.get('M12_IMAGE_NAME',case);assert image_name and all(c.isalnum() or c=='-' for c in image_name);image=D/(image_name+'.img')
if os.environ.get('M12_REUSE_IMAGE')=='1':assert image.is_file() and not image.is_symlink()
else:assert not image.exists();subprocess.run(['cp','-c',str(D/'installed.img'),str(image)],check=True);image.chmod(0o600)
USER='M12UserUnlockPassword';RECOVERY='M12RecoveryFixtureOnly256bits-0123456789abcdef0123456789abcdef';LOGIN='M12LoginPassword42'
tag=os.environ.get('M12_LOG_NAME',case);assert tag and all(c.isalnum() or c=='-' for c in tag);cutmode=os.environ.get('M12_CUT_UNLOCK')=='1';cut=False
reject_signature=os.environ.get('M12_REJECT_SIGNATURE')=='1'
assert not reject_signature or (case=='update' and image_name=='signature-rejected-r2' and tag=='signature-rejected-r2')
log=E/f'{arch}-{tag}.serial.log';assert not log.exists();checks=[]
load_stop=threading.Event();load_thread=None;load_result={"result":"not requested"}
def storage_load():
 global load_result
 start=time.monotonic();total=0;reads=0;maximum=0.0
 paths=[Path('build/m14-r5-arm64/root-v1.squashfs'),Path('build/m14-r6-amd64/root-v1.squashfs'),Path('build/m14-r6-amd64/bundles/v2.raucb')]
 try:
  while not load_stop.is_set():
   for path in paths:
    with path.open('rb',buffering=0) as f:
     fcntl.fcntl(f.fileno(),48,1) # macOS F_NOCACHE: real reads, no global cache eviction
     while not load_stop.is_set():
      before=time.monotonic();b=f.read(1024*1024);maximum=max(maximum,time.monotonic()-before)
      if not b:break
      total+=len(b);reads+=1
  load_result={"result":"verified","bytes_read":total,"read_calls":reads,"seconds":time.monotonic()-start,"maximum_read_seconds":maximum,"one_reader_F_NOCACHE":True,"read_only_inputs":[str(x) for x in paths]}
 except Exception as exc:load_result={"result":"failed","error":str(exc)}
with tempfile.TemporaryDirectory(prefix='zuno-m142-boot-') as t:
 t=Path(t);cmd=['qemu-system-aarch64' if arm else 'qemu-system-x86_64','-machine','virt' if arm else 'q35','-accel','hvf' if arm else 'tcg','-cpu','host' if arm else 'max','-m','1024','-smp','2','-display','none','-serial','stdio','-qmp',f'unix:{t}/qmp,server=on,wait=off','-nic','none','-vga','none','-device','virtio-gpu-pci,xres=1024,yres=768','-device','qemu-xhci','-device','usb-kbd','-device','usb-tablet','-drive',f'file={image},format=raw,if=virtio,cache=writeback','-fsdev',f'local,id=bundles,path={D}/bundles,security_model=none,readonly=on','-device','virtio-9p-pci,fsdev=bundles,mount_tag=m9bundles','-device','virtio-serial-pci','-chardev',f'socket,id=test,path={t}/test,server=on,wait=off','-device','virtserialport,chardev=test,name=org.zunoos.test','-fsdev',f'local,id=qatools,path={D}/tools,security_model=none,readonly=on','-device','virtio-9p-pci,fsdev=qatools,mount_tag=m147tools','-object','rng-random,id=rng,filename=/dev/urandom','-device','virtio-rng-pci,rng=rng']
 if arm:
  v=t/'vars.fd';subprocess.run(['cp','-c','/opt/homebrew/share/qemu/edk2-arm-vars.fd',str(v)],check=True);cmd+=['-drive','if=pflash,unit=0,format=raw,readonly=on,file=/opt/homebrew/share/qemu/edk2-aarch64-code.fd','-drive',f'if=pflash,unit=1,format=raw,file={v}']
 if case=='badboot':
  index=cmd.index('-fsdev')+1
  cmd[index]=cmd[index].replace(f'path={D}/bundles,',f'path={D}/bundles-badboot-as-v2,')
 if reject_signature:
  index=cmd.index('-fsdev')+1
  cmd[index]=cmd[index].replace(f'path={D}/bundles,',f'path={D}/bundles-badsig,')
 p=q=port=None;sent=0;next_query=0;agent_seen=0;final=False;stage=False;gui=False;reboot_sent=False;attempt_at=0
 def text():return log.read_text(errors='replace')
 def send(s):port.sendall((s+'\n').encode())
 def click(x,y):
  # Prime absolute tablet position before the target motion, matching ordinary flows.
  q.execute('input-send-event',{'events':[{'type':'abs','data':{'axis':'x','value':0}},{'type':'abs','data':{'axis':'y','value':0}}]});time.sleep(.15);q.click(x,y)

 def wait(marker,seconds=60):
  end=time.monotonic()+seconds
  while marker not in text():assert p.poll() is None and time.monotonic()<end,marker;time.sleep(.1)
 def fresh148(marker,action,seconds=90):
  before=text().count(marker);action();deadline=time.monotonic()+seconds
  while text().count(marker)<=before:assert p.poll() is None and time.monotonic()<deadline,marker;time.sleep(.1)
 def system148():
  fresh148('ZUNO_M148 SYSTEM_OPEN',lambda:q.key('f12'));wait('ZUNO_M148 SYSTEM_SNAPSHOT valid=1',60)
  expected=('B','v2','ready','A') if case=='update' and not reject_signature else ('A','v1','failed','A') if reject_signature else ('A','v1','pending','A') if case=='badboot' else ('A','v1','none','-')
  record=re.findall(r'ZUNO_M148 SYSTEM_SNAPSHOT valid=1 ([^\r\n]+)',text())[-1]
  assert ('arch='+('aarch64' if arm else 'x86_64')) in record and 'kernel=7.3.4-zuno-m12' in record
  slot,version,state,source=expected;assert f'version={version} slot={slot} update={state} source={source}' in record,record
  def shot148(label):
   time.sleep(1);f=E/f'{arch}-{tag}-{label}.ppm';q.execute('screendump',{'filename':str(f.resolve())});png(f,f.with_suffix('.png'),(1024,768));f.unlink()
  shot148('system');fresh148('ZUNO_M1410 REPORT_SAVED ok=1 file=system-report-001.txt',lambda:q.key('s'));shot148('report-saved');fresh148('M1410_CONTROLS_BOUNDARY_VERIFIED',lambda:send('SYSTEM_PROBE'),60)
  count=text().count('ZUNO_M148 SYSTEM_SNAPSHOT');time.sleep(35);assert text().count('ZUNO_M148 SYSTEM_SNAPSHOT')==count
  fresh148('M1410_CONTROLS_NO_IDLE_DAEMON',lambda:send('CONTROLS_IDLE'),60)
  fresh148('ZUNO_M148 SYSTEM_SNAPSHOT valid=1',lambda:q.key('r'));shot148('system-refresh');fresh148('ZUNO_M148 SYSTEM_RETURN',lambda:q.key('esc'));fresh148('ZUNO_DESKTOP PAGE id=1',lambda:chord(q,'ctrl','1'))
  chord(q,'ctrl','f');q.key('esc');chord(q,'ctrl','f')
  for ch in 'system-report-001.txt':q.key('dot' if ch=='.' else 'minus' if ch=='-' else ch)
  wait('SEARCH bytes=21 matches=1');q.key('ret');fresh148('ZUNO_M110 DOCUMENT_OPEN bytes=',lambda:q.key('ret'));shot148('report-open')
  checks.append('System snapshot matches booted slot/version/request state; UID996 allowed, UID993 filesystem/root peer denied, argument injection refused; no background polling and broker exits idle; explicit refresh reactivates it')
 try:
  with log.open('xb') as f:
   p=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=f,stderr=f);end=time.monotonic()+30
   while not (t/'qmp').exists():assert p.poll() is None and time.monotonic()<end;time.sleep(.1)
   q=QMP(t/'qmp');port=socket.socket(socket.AF_UNIX);port.connect(str(t/'test'));end=time.monotonic()+1200
   while p.poll() is None:
    s=text();assert time.monotonic()<end,'boot workflow deadline'
    if not final and time.monotonic()>next_query:assert q.execute('query-status')['status'] not in ['io-error','internal-error'];next_query=time.monotonic()+1
    prompts=s.count('Enter passphrase for ')
    if prompts>sent:
     if cutmode:
      assert 'M12_BOOT_TRIAL slot=A try=0' in s;q.execute('stop');q.execute('quit');p.wait(timeout=30);cut=True;checks.append('power cut at synced unlock prompt');break
     key='M12WrongUnlockPassword' if case=='wrong' else RECOVERY if case=='recovery' else USER
     time.sleep(.3)
     for ch in key+'\n':p.stdin.write(ch.encode());p.stdin.flush();time.sleep(.05)
     sent+=1;checks.append('credential supplied without logging')
    count=s.count('M12_AGENT_READY')
    if reject_signature and stage and not final and 'INSTALL_WORKER_FAILED' in s and 'M142_CALLER_EXIT=75' in s and 'ZUNO_M9 STAGE_REJECTED_OR_FAILED' not in s:
     assert 'signature verification failed:' in s.lower()
     send('STATUS');wait('M142_STATUS_EXIT=1',40);s=text()
     assert 'ZUNO_M9 STAGE_REJECTED_OR_FAILED' in s
     checks.append('pending caller final signature refusal obtained through explicit stage-status')
    if reject_signature and stage and 'ZUNO_M9 STAGE_REJECTED_OR_FAILED' in s and not final:
     assert 'signature verification failed:' in s.lower() and count==1 and 'GRUB_SELECT slot=B' not in s
     system148();click(668,740);wait('ZUNO_DESKTOP PAGE id=5');click(450,210);click(100,320)
     checks.append('modified bundle signature rejected without candidate boot; native GUI shutdown');final=True
    if count>agent_seen:
     agent_seen=count
     if case in ['update','badboot'] and not stage:
      bus_before146=text().count('M146_BUS_POLICY_VERIFIED');send('BUS_POLICY');bus_deadline146=time.monotonic()+60
      while text().count('M146_BUS_POLICY_VERIFIED')<=bus_before146:
       assert 'M146_COMMAND_FAILED' not in text(),'bus policy command failed'
       assert p.poll() is None and time.monotonic()<bus_deadline146;time.sleep(.1)
      checks.append('initial healthy slot bus notification/discovery/refusal matrix verified')
      # Create a new document through the actual C++ desktop before updating.
      fresh148('ZUNO_DESKTOP PAGE id=1',lambda:click(408,740));chord(q,'ctrl','n')
      def type_text(value):
       for ch in value:
        if ch.isupper():chord(q,'shift',ch.lower())
        else:q.key('spc' if ch==' ' else 'dot' if ch=='.' else 'minus' if ch=='-' else ch)
      type_text('m12-user-note.txt');q.key('tab');type_text('Created before signed update');chord(q,'ctrl','s');wait('FILE_ACTION kind=5 ok=1')
      send('CHECK_USER');wait('M12_USER_FILE_VERIFIED');send('SNAP_USER');wait('M12_USER_SNAPSHOT_END')
      snapshot={}
      for kind,mode,uid,gid,digest,name in re.findall(r'M12_TREE (file|directory|other) (\d+) (\d+) (\d+) ([0-9a-f]{64}|-) ([A-Za-z0-9+/=]+)',text()):
       row={'type':kind,'mode':int(mode,8),'uid':int(uid),'gid':int(gid)}
       if kind=='file':row['sha256']=digest
       snapshot[base64.b64decode(name).decode()]=row
      assert snapshot and 'm12-user-note.txt' in snapshot
      (E/f'{arch}-{tag}-user-before.json').write_text(json.dumps(snapshot,indent=2)+'\n');checks.append('native GUI document saved and complete user tree snapshotted before update')
      hold = tag in ['stalled-update', 'interrupted-update']
      call_started=time.monotonic()
      attempt_at=len(text());send('UPDATE_ASYNC');stage=True
      if hold:
       wait('Copying image to rootfs.1',180)
       if tag=='stalled-update':load_thread=threading.Thread(target=storage_load,daemon=True);load_thread.start()
       send('STALL');wait('M142_RAUC_STOPPED');held=time.monotonic()
       if tag=='stalled-update':
        wait('M142_CALLER_EXIT=75',230)
        assert time.monotonic()-call_started>=179 and time.monotonic()>held and 'STAGE_COMPLETE' not in text() and 'GRUB_SELECT slot=B' not in text()
        send('BUSY');wait('M142_BUSY_REFUSED_UNCHANGED',40)
        send('STATUS');wait('M142_STATUS_EXIT=75',40)
        send('RECEIPT');wait('M142_RECEIPT_END');assert ' pending' in text()
        send('CONTINUE');wait('INSTALL_WORKER_COMPLETE verified_exit=0',300);load_stop.set();load_thread.join(timeout=120);assert not load_thread.is_alive() and load_result['result']=='verified' and load_result['bytes_read']>=128*1024**2;time.sleep(2)
        send('STATUS');wait('M142_STATUS_EXIT=0',40);wait('STAGE_COMPLETE');send('REBOOT');reboot_sent=True
        checks.append('real RAUC process suspended across 180-second caller window; pending=75, no reboot, concurrent update refused without changing candidate; true completion then reboot')
       else:
        send('INTERRUPT');wait('M142_WORKER_INTERRUPTED');wait('M142_CALLER_EXIT=1',40)
        send('STATUS');wait('STAGE_INTERRUPTED reboot_allowed=0',40);wait('M142_STATUS_EXIT=1',40)
        assert 'STAGE_COMPLETE' not in text() and 'GRUB_SELECT slot=B' not in text()
        send('BUSY');wait('M142_BUSY_REFUSED_UNCHANGED',40)
        send('CONTINUE');wait('M142_RAUC_CONTINUED');deadline=time.monotonic()+300
        while True:
         before=text().count('M142_IDLE_END');check_at=len(text());send('IDLE')
         while text().count('M142_IDLE_END')<=before:assert p.poll() is None and time.monotonic()<deadline;time.sleep(.1)
         if 's "idle"' in text()[check_at:].split('M142_IDLE_END')[0]:break
         assert time.monotonic()<deadline;time.sleep(3)
        before=text().count('M142_STATUS_EXIT=1');status_at=len(text());send('STATUS');deadline=time.monotonic()+40
        while text().count('M142_STATUS_EXIT=1')<=before:assert p.poll() is None and time.monotonic()<deadline;time.sleep(.1)
        assert 'STAGE_INTERRUPTED reboot_allowed=0' in text()[status_at:] and 'STAGE_COMPLETE' not in text()[status_at:]
        attempt_at=len(text());send('UPDATE_ASYNC')
        checks.append('killed owning worker leaves interrupted receipt and retained candidate; no false ready; busy backend refused; retry only after backend idle and real completion')
      checks.append('candidate request submitted; verification still required')
     else:
      if case in ['update','badboot']:
       before=text().count('M12_USER_FILE_VERIFIED');send('CHECK_USER');stop=time.monotonic()+30
       while text().count('M12_USER_FILE_VERIFIED')<=before:assert p.poll() is None and time.monotonic()<stop;time.sleep(.1)
      if case=='badboot':
       send('MISSING');wait('M142_MISSING_REFUSED',60);start_of_status=len(text());send('STATUS');wait('M142_STATUS_EXIT=1',40)
       assert 'STAGE_INTERRUPTED reboot_allowed=0' in text()[start_of_status:] and 'STAGE_COMPLETE' not in text()[start_of_status:]
       checks.append('old ready receipt from failed-boot installation cannot authorize missing new request; early worker error leaves no idle daemon')
      if case=='user' and tag=='user':
       def fresh(marker,action,seconds=90):
        before=text().count(marker);action();deadline=time.monotonic()+seconds
        while text().count(marker)<=before:
         assert 'M146_COMMAND_FAILED' not in text() and 'M144_COMMAND_FAILED' not in text() and 'M145_COMMAND_FAILED' not in text(),'QA command failed; see guest diagnostics'
         assert p.poll() is None and time.monotonic()<deadline,marker;time.sleep(.1)
       def click145(x,y):
        # Identical absolute coordinates emit no device motion after a new surface.
        # Move away first, then exercise real pointer travel and the target click.
        q.execute('input-send-event',{'events':[{'type':'abs','data':{'axis':'x','value':0}},{'type':'abs','data':{'axis':'y','value':0}}]});time.sleep(.15)
        click(x,y)
       def shot143(label):
        time.sleep(1);shot=E/f'{arch}-isolation-{label}.ppm';q.execute('screendump',{'filename':str(shot.resolve())});png(shot,shot.with_suffix('.png'),(1024,768));shot.unlink()
       fresh('role=settings width=800 height=680',lambda:click145(460,740));time.sleep(1)
       fresh('M143_ISOLATION_VERIFIED',lambda:send('ISOLATION'))
       fresh('M146_BUS_POLICY_VERIFIED',lambda:send('BUS_POLICY'))
       q.key('f10');wait('role=settings width=1024 height=768 maximized=1');shot143('settings')
       fresh('M5_PICKER_REQUEST',lambda:q.key('o'));wait('role=picker');time.sleep(1)
       fresh('FILE_READ opened=1',lambda:q.key('ret'));shot143('grant')
       time.sleep(1)
       fresh('LOGOUT',lambda:q.key('esc'))
       fresh('role=settings width=800 height=680',lambda:click145(460,740));time.sleep(1)
       fresh('M143_SESSION_RESTART_VERIFIED',lambda:send('RESTART_SESSION'),150);time.sleep(2)
       assert 'BUG: finalizing a layer' not in text(),'teardown still leaves views'
       for repeat144 in range(2):
        fresh('action=minimize',lambda:q.key('m'));shot143('minimized'+str(repeat144))
        fresh('M143_SESSION_RESTART_VERIFIED',lambda:send('RESTART_SESSION'),150);time.sleep(1)
        assert 'BUG: finalizing a layer' not in text(),'repeated teardown still leaves views'
       fresh('role=settings width=1024 height=768 maximized=1',lambda:q.key('f10'));shot143('restart')
       fresh('M143_MISSING_ENDPOINT_RECOVERED',lambda:send('MISSING_ENDPOINT'),120);time.sleep(2)
       shot143('recovered')
       before_launcher=text().count('role=launcher width=1024 height=768')
       fresh('LOGOUT',lambda:q.key('esc'));send('SESSION_RESTART_NOW');wait('M144_QUICK_RESTART_DONE',150)
       deadline=time.monotonic()+90
       while text().count('role=launcher width=1024 height=768')<=before_launcher:assert p.poll() is None and time.monotonic()<deadline;time.sleep(.1)
       assert 'BUG: finalizing a layer' not in text(),'near-close teardown leaves views'
       fresh('LOCK_MAPPED',lambda:chord(q,'meta_l','l'))
       old_unlock=text().count('UNLOCKED');old_lock=text().count('LOCK_MAPPED')
       send('SESSION_RESTART_LOCKED');wait('M144_LOCKED_RESTART_DONE',150)
       deadline=time.monotonic()+90
       while text().count('LOCK_MAPPED')<=old_lock:assert p.poll() is None and time.monotonic()<deadline;time.sleep(.1)
       for c144 in 'wrong123':q.key(c144)
       fresh('AUTH_DENIED',lambda:q.key('ret'),60)
       assert text().count('UNLOCKED')==old_unlock
       shot143('locked-denial');q.key('esc')
       for c144 in LOGIN:
        if c144.isupper():chord(q,'shift',c144.lower())
        else:q.key(c144)
       fresh('AUTH_SUCCESS',lambda:q.key('ret'),60);wait('UNLOCKED');shot143('locked-recovery');time.sleep(1)
       assert 'BUG: finalizing a layer' not in text(),'locked restart leaves views'
       # Full stop removes disposable directories; guard preserves authentication state.
       fresh('role=settings width=800 height=680',lambda:click145(460,740));time.sleep(1)
       launch_before=text().count('role=launcher width=1024 height=768')
       fresh('M145_UNLOCKED_STOP_START_VERIFIED',lambda:send('UNLOCKED_STOP_START'),150)
       deadline=time.monotonic()+90
       while text().count('role=launcher width=1024 height=768')<=launch_before:assert p.poll() is None and time.monotonic()<deadline;time.sleep(.1)
       fresh('role=settings width=800 height=680',lambda:click145(460,740));time.sleep(1)
       fresh('M143_ISOLATION_VERIFIED',lambda:send('ISOLATION'));shot143('runtime-reopened')
       fresh('LOGOUT',lambda:q.key('esc'));time.sleep(1)
       fresh('LOCK_MAPPED',lambda:chord(q,'meta_l','l'))
       lock_before145=text().count('LOCK_MAPPED');unlock_before145=text().count('UNLOCKED')
       fresh('M145_LOCKED_STOP_START_VERIFIED',lambda:send('LOCKED_STOP_START'),150)
       deadline=time.monotonic()+90
       while text().count('LOCK_MAPPED')<=lock_before145:assert p.poll() is None and time.monotonic()<deadline;time.sleep(.1)
       assert text().count('UNLOCKED')==unlock_before145;shot143('locked-full-stop')
       fresh('M145_UNPRIVILEGED_GUARD_STOP_DENIED',lambda:send('APP_GUARD_DENIAL'),30)
       lock_before145=text().count('LOCK_MAPPED')
       fresh('M145_LOCKED_CRASH_START_VERIFIED',lambda:send('LOCKED_CRASH_START'),150)
       deadline=time.monotonic()+90
       while text().count('LOCK_MAPPED')<=lock_before145:assert p.poll() is None and time.monotonic()<deadline;time.sleep(.1)
       assert text().count('UNLOCKED')==unlock_before145
       for c145 in 'wrong123':q.key(c145)
       fresh('AUTH_DENIED',lambda:q.key('ret'),60)
       assert text().count('UNLOCKED')==unlock_before145;shot143('crash-locked-denial');q.key('esc')
       for c145 in LOGIN:
        if c145.isupper():chord(q,'shift',c145.lower())
        else:q.key(c145)
       fresh('AUTH_SUCCESS',lambda:q.key('ret'),60);shot143('crash-locked-recovery')
       fresh('M146_BUS_POLICY_VERIFIED',lambda:send('BUS_POLICY'))
       checks.append('unlocked full stop cleans server/app runtime; fresh GUI and isolated socket work; locked stop and intentional SIGKILL retain lock state; app cannot stop guard; wrong password denied then correct PAM unlock')
       checks.append('repeated/minimized/near-close restarts; locked restart remains locked, wrong password denied, correct PAM unlock')
       checks.append('private runtime kernel permission matrix; actual GUI Settings and file-grant; ordinary reopen; compositor restart rebind; missing endpoint fails closed and recovers')
      if case=='user' and tag=='user':
       system148()
       # Warm the actual new gallery/menu/font caches before unchanged idle gates.
       q.key('f6');shot143('resource-wallpaper-library');q.key('esc');q.key('esc')
       menu_before=text().count('ZUNO_INPUT_MENU open=1');click145(925,16);deadline=time.monotonic()+30
       while text().count('ZUNO_INPUT_MENU open=1')<=menu_before:assert p.poll() is None and time.monotonic()<deadline;time.sleep(.1)
       shot143('resource-language-menu');q.key('esc');click145(408,740)
       checks.append('gallery thumbnails and all native language labels warmed before fixed idle RAM/CPU measurements')
      time.sleep(60 if case=='user' and tag=='user' else 10);send('CHECK' if case=='user' and tag=='user' else 'CHECK_FAST');wait('M12_CHECK_END',120)
      if case=='user' and tag=='user':
       for repeat in range(2):
        before=text().count('M12_CHECK_END');send('CHECK');stop=time.monotonic()+120
        while text().count('M12_CHECK_END')<=before:assert p.poll() is None and time.monotonic()<stop;time.sleep(.1)
      checks.append('encrypted state/private file/identity verified')
      if case=='update':assert 'slot=B' in text() and 'v2' in text();checks.append('candidate B v2 booted')
      if case=='badboot':assert text().count('GRUB_SELECT slot=A')>=2 and 'GRUB_SELECT slot=B' in text();checks.append('failed B returned to A')
      if os.environ.get('M14_RELOAD')=='1':
       before=text().count('role=launcher width=1024 height=768')
       send('RELOAD');wait('M14_MODULE_RELOAD_VERIFIED',90)
       end=time.monotonic()+90
       while text().count('role=launcher width=1024 height=768')<=before:assert p.poll() is None and time.monotonic()<end;time.sleep(.1)
       checks.append('ordinary root module unload/reload and compositor restart')
      # New provisioned login password must unlock actual native PAM lock.
      lock_before=text().count('LOCK_MAPPED');auth_before=text().count('AUTH_SUCCESS')
      chord(q,'meta_l','l');deadline=time.monotonic()+90
      while text().count('LOCK_MAPPED')<=lock_before:assert p.poll() is None and time.monotonic()<deadline;time.sleep(.1)
      for c in LOGIN:
       if c.isupper():chord(q,'shift',c.lower())
       else:q.key(c)
      q.key('ret');deadline=time.monotonic()+60
      while text().count('AUTH_SUCCESS')<=auth_before:assert p.poll() is None and time.monotonic()<deadline;time.sleep(.1)
      time.sleep(1.5);checks.append('provisioned PAM password verified')
      if not (case=='user' and tag=='user'):system148()
      shot=E/f'{arch}-{tag}.ppm';q.execute('screendump',{'filename':str(shot.resolve())});png(shot,shot.with_suffix('.png'),(1024,768));shot.unlink();send('POWEROFF');final=True
    if stage and not reject_signature and 'ZUNO_M9 STAGE_REJECTED_OR_FAILED' in s:raise RuntimeError('expected signed candidate installation failed')
    if stage and not reject_signature and not reboot_sent and not final:
     attempt=s[attempt_at:]
     if 'M142_CALLER_EXIT=1' in attempt:raise RuntimeError('asynchronous update caller failed')
     if 'INSTALL_WORKER_COMPLETE verified_exit=0' in attempt and ('M142_CALLER_EXIT=0' in attempt or 'M142_CALLER_EXIT=75' in attempt):
      if 'M142_CALLER_EXIT=75' in attempt:
       before=text().count('M142_STATUS_EXIT=0');send('STATUS');deadline=time.monotonic()+40
       while text().count('M142_STATUS_EXIT=0')<=before:assert p.poll() is None and time.monotonic()<deadline;time.sleep(.1)
       checks.append('pending result retained; explicit status confirmed real completion before reboot')
      else:assert 'STAGE_COMPLETE inactive_ready=1 reboot_required=1' in attempt
      send('REBOOT');reboot_sent=True
    if 'You are in emergency mode' in s or 'grub rescue>' in s:raise RuntimeError('boot emergency')
    time.sleep(.1)
   assert p.returncode==0
  s=text()
  if cutmode:assert cut and 'M12_ENCRYPTED_STATE_UNLOCKED' not in s
  elif case=='wrong':assert 'M12_UNLOCK_FAILED_NO_DESKTOP' in s and 'M12_AGENT_READY' not in s and sent==3;checks.append('three wrong keys denied without desktop')
  elif reject_signature:
   assert final and sent==1 and 'ZUNO_M9 STAGE_REJECTED_OR_FAILED' in s and 'signature verification failed:' in s.lower()
  else:
   assert final and 'M12_ENCRYPTED_STATE_UNLOCKED' in s
   assert 'M12_KERNEL_RELEASE=7.3.4-zuno-m12' in s and 'M12_PAGE_SIZE=4096' in s and 'M12_PRIVATE_SHADOW_DENIED' in s
   assert sent=={'user':1,'recovery':1,'update':2,'badboot':3}[case] and 'No key available with this passphrase' not in s
  assert 'BUG: finalizing a layer' not in s and 'BUG: layer_list' not in s
  assert 'ZUNO_M144 TEARDOWN_COMPLETE' in s
  assert 'CONFIRM_MARKED slot=A direct_dbus=1' in s
  if case=='badboot':assert 'CONFIRM_MARKED slot=B' not in s
  elif case=='update' and not reject_signature:assert 'CONFIRM_MARKED slot=B direct_dbus=1' in s
  if not reject_signature:assert 'M14_UPDATER_IDLE_NO_DAEMON' in s
  (E/f'{arch}-{tag}.json').write_text(json.dumps({'result':'verified','arch':arch,'case':case,'checks':checks,'unlock_prompts':sent,'command':cmd,'serial_sha256':hashlib.sha256(log.read_bytes()).hexdigest(),'physical_arm64':'pending','external_read_load':load_result},indent=2)+'\n')
 except BaseException:
  if p and p.poll() is None and q:
   try:
    failshot=E/f'{arch}-{tag}-failure.ppm';q.execute('screendump',{'filename':str(failshot.resolve())});png(failshot,failshot.with_suffix('.png'),(1024,768));failshot.unlink()
   except Exception:pass
  raise
 finally:
  load_stop.set()
  if load_thread:load_thread.join(timeout=120)
  if p and p.poll() is None:
   try:
    if port:send('POWEROFF');p.wait(timeout=30)
   except (OSError,subprocess.TimeoutExpired):pass
   if p.poll() is None:p.kill();p.wait()
  if port:port.close()
  if q:q.close()
print('M12_BOOT_WORKFLOW_PASS',arch,case)
