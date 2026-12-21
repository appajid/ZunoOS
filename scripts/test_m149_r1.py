from pathlib import Path
import os,sys,subprocess,tempfile,time,socket,json,hashlib,re
from test_graphics import QMP
from test_desktop import chord
from m110_screenshot import png
arch,flow=sys.argv[1:];arm=arch=='arm64';assert arch in ['arm64','amd64']
assert flow in ['candidate-first','candidate-cold','candidate-recovery','fallback-first','fallback-cold']
case=flow.split('-')[0];first=flow.endswith('-first');fallback=case=='fallback';slot='A' if fallback else 'B';version='v1' if fallback else 'v2';state='pending' if fallback else 'ready'
E=Path('evidence/m14.9-r1');D=Path(f'build/m149-r1-{arch}').resolve();image=D/(case+'.img');assert image.stat().st_mode&0o200
log=E/f'{arch}-{flow}.serial.log';assert not log.exists();note='m149-persistence.txt';contents='ZunoOS fallback persistence' if fallback else 'ZunoOS ordinary slot persistence'
credential='M12RecoveryFixtureOnly256bits-0123456789abcdef0123456789abcdef' if flow.endswith('-recovery') else 'M12UserUnlockPassword'
with tempfile.TemporaryDirectory(prefix='zuno-m149-') as tmp:
 t=Path(tmp);cmd=['qemu-system-aarch64' if arm else 'qemu-system-x86_64','-machine','virt' if arm else 'q35','-accel','hvf' if arm else 'tcg','-cpu','host' if arm else 'max','-m','1024','-smp','2','-display','none','-serial','stdio','-qmp',f'unix:{t}/qmp,server=on,wait=off','-nic','none','-vga','none','-device','virtio-gpu-pci,xres=1024,yres=768','-device','qemu-xhci','-device','usb-kbd','-device','usb-tablet','-drive',f'file={image},format=raw,if=virtio,cache=writeback','-device','virtio-serial-pci','-chardev',f'socket,id=test,path={t}/test,server=on,wait=off','-device','virtserialport,chardev=test,name=org.zunoos.test','-object','rng-random,id=rng,filename=/dev/urandom','-device','virtio-rng-pci,rng=rng']
 if arm:
  v=t/'vars.fd';subprocess.run(['cp','-c','/opt/homebrew/share/qemu/edk2-arm-vars.fd',str(v)],check=True);cmd+=['-drive','if=pflash,unit=0,format=raw,readonly=on,file=/opt/homebrew/share/qemu/edk2-aarch64-code.fd','-drive',f'if=pflash,unit=1,format=raw,file={v}']
 p=q=port=None;sent=0
 def text():return log.read_text(errors='replace')
 def pump():
  global sent
  n=text().count('Enter passphrase for ')
  if n>sent:
   assert n==sent+1
   for ch in credential+'\n':p.stdin.write(ch.encode());p.stdin.flush();time.sleep(.05)
   sent+=1
 def wait(marker,seconds=120):
  end=time.monotonic()+seconds
  while marker not in text():assert p.poll() is None and time.monotonic()<end,marker;pump();time.sleep(.1)
 def fresh(marker,action,seconds=90):
  before=text().count(marker);action();end=time.monotonic()+seconds
  while text().count(marker)<=before:assert p.poll() is None and time.monotonic()<end,marker;pump();time.sleep(.1)
 def click(x,y):
  q.execute('input-send-event',{'events':[{'type':'abs','data':{'axis':'x','value':0}},{'type':'abs','data':{'axis':'y','value':0}}]});time.sleep(.15);q.click(x,y)
 def type_text(value):
  for ch in value:
   if ch.isupper():chord(q,'shift',ch.lower())
   else:q.key({' ':'spc','.':'dot','-':'minus'}.get(ch,ch))
 def shot(label):
  time.sleep(1);f=E/f'{arch}-{flow}-{label}.ppm';q.execute('screendump',{'filename':str(f.resolve())});png(f,f.with_suffix('.png'),(1024,768));f.unlink()
 started=time.monotonic()
 try:
  with log.open('xb') as out:
   p=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=out,stderr=out);end=time.monotonic()+60
   while not (t/'qmp').exists():assert p.poll() is None and time.monotonic()<end;time.sleep(.1)
   q=QMP(t/'qmp');port=socket.socket(socket.AF_UNIX);port.connect(str(t/'test'));port.settimeout(.2)
   wait('Enter passphrase for ',1200);pump();wait(f'ZUNO_M9 HEALTHY slot={slot}',180);wait('role=launcher width=1024 height=768');time.sleep(1)
   if fallback and first:
    assert 'GRUB_SELECT slot=B' in text() and 'HEALTH_FAILED slot=B version=badboot' in text() and 'GRUB_SELECT slot=A' in text() and sent==2
    assert 'HEALTHY slot=B' not in text() and 'CONFIRM_MARKED slot=B' not in text()
   else:assert sent==1 and f'GRUB_SELECT slot={slot}' in text() and ('GRUB_SELECT slot=B' not in text() if fallback else 'GRUB_SELECT slot=A' not in text())
   assert f'CONFIRM_MARKED slot={slot} direct_dbus=1' in text()
   fresh('ZUNO_DESKTOP PAGE id=1',lambda:click(342,740))
   if first:
    chord(q,'ctrl','n');type_text(note);q.key('tab');type_text(contents);fresh('FILE_ACTION kind=5 ok=1',lambda:chord(q,'ctrl','s'))
   chord(q,'ctrl','f');type_text(note);wait(f'SEARCH bytes={len(note)} matches=1');q.key('ret');fresh(f'DOCUMENT_OPEN bytes={len(contents)}',lambda:q.key('ret'));shot('note')
   fresh('ZUNO_M148 SYSTEM_OPEN',lambda:q.key('f12'));wait('ZUNO_M148 SYSTEM_SNAPSHOT valid=1');shot('system')
   snap=text().count('ZUNO_M148 SYSTEM_SNAPSHOT');time.sleep(35);assert text().count('ZUNO_M148 SYSTEM_SNAPSHOT')==snap
   fresh('ZUNO_M148 SYSTEM_SNAPSHOT valid=1',lambda:q.key('r'));shot('system-refresh');fresh('ZUNO_M148 SYSTEM_RETURN page=1',lambda:q.key('esc'))
   records=re.findall(r'ZUNO_M148 SYSTEM_SNAPSHOT valid=1 ([^\r\n]+)',text());assert len(records)==2 and 'ZUNO_M148 SYSTEM_SNAPSHOT valid=0' not in text()
   for r in records:assert 'arch='+('aarch64' if arm else 'x86_64') in r and f'kernel=7.3.4-zuno-m12 version={version} slot={slot} update={state} source=A' in r,r
   if first:
    fresh('role=settings width=800 height=680',lambda:click(430,740));time.sleep(1);q.key('f10');wait('role=settings width=1024 height=768 maximized=1');shot('settings');fresh('role=settings width=800 height=680',lambda:q.key('f10'))
    fresh('M5_PICKER_REQUEST',lambda:q.key('o'));wait('role=picker');time.sleep(1);fresh('FILE_READ opened=1',lambda:q.key('ret'));shot('grant');fresh('LOGOUT',lambda:q.key('esc'))
    fresh('LOCK_MAPPED',lambda:chord(q,'meta_l','l'));type_text('wrong123');fresh('AUTH_DENIED',lambda:q.key('ret'));shot('denied');q.key('esc');type_text('M12LoginPassword42');fresh('AUTH_SUCCESS',lambda:q.key('ret'));shot('unlocked')
   try:protocol=port.recv(1)
   except socket.timeout:protocol=b''
   assert protocol==b''
   fresh('ZUNO_DESKTOP PAGE id=5',lambda:click(742,740));click(450,210);click(100,320);p.wait(timeout=120);assert p.returncode==0
  s=text()
  for bad in ['M12_AGENT_READY','M147_DIAGNOSTIC_TOOLS','zuno-m147-observer.service','Kernel panic','You are in emergency mode','Segmentation fault','segfault at','BUG: finalizing a layer','Out of memory: Killed process']:assert bad not in s,bad
  assert s.count('AUTH_DENIED')==int(first) and s.count('AUTH_SUCCESS')==int(first) and 'reboot: Power down' in s
  (E/f'{arch}-{flow}.json').write_text(json.dumps({'result':'verified','flow':flow,'case':case,'slot':slot,'version':version,'unlock':'recovery fixture' if flow.endswith('-recovery') else 'user fixture','encrypted_unlocks':sent,'QA_protocol_bytes':0,'normal_initrd_no_shares':True,'command':cmd,'serial_sha256':hashlib.sha256(log.read_bytes()).hexdigest(),'note':note,'content':contents,'seconds':'not a controlled boot-performance measurement','workflow_wall_seconds':time.monotonic()-started},indent=2)+'\n')
  (E/f'{arch}-{flow}-runtime.exit').write_text('0\n');print('M149_WORKFLOW_PASS',arch,flow,flush=True)
 finally:
  if p and p.poll() is None:
   if q:
    q.execute('system_powerdown')
    try:p.wait(timeout=30)
    except subprocess.TimeoutExpired:q.execute('quit');p.wait(timeout=10)
  if port:port.close()
  if q:q.close()
