from pathlib import Path
import subprocess,tempfile,time,socket,json,hashlib,sys
from test_graphics import QMP
from test_desktop import chord
from m110_screenshot import png
E=Path('evidence/a2.1-r5')
assert (E/'runtime-ready-r7.json').exists(),'Host must verify current preflight, tools, case files and stopped compiler first'
for a in ['amd64']:
 assert (E/'runtime-ready-r7.json').exists()
 D=Path(f'build/a21-r7-{a}').resolve();arm=a=='arm64';log=E/f'{a}.serial.log';assert not log.exists()
 with tempfile.TemporaryDirectory(prefix='zuno-a21-') as td:
  t=Path(td);cmd=['qemu-system-aarch64' if arm else 'qemu-system-x86_64','-machine','virt' if arm else 'q35','-accel','hvf' if arm else 'tcg','-cpu','host' if arm else 'max','-m','1024','-smp','2','-display','none','-serial','stdio','-qmp',f'unix:{t}/qmp,server=on,wait=off','-nic','none','-vga','none','-device','virtio-gpu-pci,xres=1024,yres=768','-device','qemu-xhci','-device','usb-kbd','-device','usb-tablet','-drive',f'file={D}/case.img,format=raw,if=virtio,cache=writeback','-fsdev',f'local,id=bundles,path={D}/bundles,security_model=none,readonly=on','-device','virtio-9p-pci,fsdev=bundles,mount_tag=m9bundles','-device','virtio-serial-pci','-chardev',f'socket,id=test,path={t}/test,server=on,wait=off','-device','virtserialport,chardev=test,name=org.zunoos.test','-fsdev',f'local,id=tools,path={D}/tools,security_model=none,readonly=on','-device','virtio-9p-pci,fsdev=tools,mount_tag=m147tools','-object','rng-random,id=rng,filename=/dev/urandom','-device','virtio-rng-pci,rng=rng']
  if arm:
   v=t/'vars.fd';subprocess.run(['cp','-c','/opt/homebrew/share/qemu/edk2-arm-vars.fd',str(v)],check=True);cmd+=['-drive','if=pflash,unit=0,format=raw,readonly=on,file=/opt/homebrew/share/qemu/edk2-aarch64-code.fd','-drive',f'if=pflash,unit=1,format=raw,file={v}']
  q=port=None
  def text():return log.read_text(errors='replace')
  def wait(marker,seconds=180):
   end=time.monotonic()+seconds
   while marker not in text():
    current=text()
    if marker.startswith('A2_TEST_RESULT') and 'A2_TEST_RESULT ' in current:raise AssertionError('Backend test failed; inspect preserved serial log')
    assert p.poll() is None and time.monotonic()<end,marker;time.sleep(.1)
  def fresh(marker,action):
   before=text().count(marker);action();end=time.monotonic()+90
   while text().count(marker)<=before:assert p.poll() is None and time.monotonic()<end,marker;time.sleep(.1)
  def acknowledged(marker,events):
   before=text().count(marker);end=time.monotonic()+90
   try:
    for ev in events:q.execute('input-send-event',{'events':[ev]})
    while text().count(marker)<=before:assert p.poll() is None and time.monotonic()<end,marker;time.sleep(.1)
   finally:
    for ev in reversed(events):
     up={'type':ev['type'],'data':dict(ev['data'],down=False)};q.execute('input-send-event',{'events':[up]})
  def click_ack(marker,x,y):
   q.execute('input-send-event',{'events':[{'type':'abs','data':{'axis':'x','value':round(x*32767/1023)}},{'type':'abs','data':{'axis':'y','value':round(y*32767/767)}}]});time.sleep(.15)
   acknowledged(marker,[{'type':'btn','data':{'down':True,'button':'left'}}])
  def key_ack(marker,key):acknowledged(marker,[{'type':'key','data':{'down':True,'key':{'type':'qcode','data':key}}}])
  def shot(label):
   time.sleep(1);f=E/f'{a}-{label}.ppm';q.execute('screendump',{'filename':str(f.resolve())});png(f,f.with_suffix('.png'),(1024,768));f.unlink()
  def typing(s):
   for c in s:
    if c.isupper():chord(q,'shift',c.lower())
    else:q.key(c)
  try:
   with log.open('xb') as out:
    p=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=out,stderr=out)
    end=time.monotonic()+60
    while not (t/'qmp').exists():assert p.poll() is None and time.monotonic()<end;time.sleep(.1)
    q=QMP(t/'qmp');port=socket.socket(socket.AF_UNIX);port.connect(str(t/'test'))
    wait('Enter passphrase for ',1200)
    for c in 'M12UserUnlockPassword\n':p.stdin.write(c.encode());p.stdin.flush();time.sleep(.05)
    wait('ZUNO_M9 HEALTHY slot=A');wait('A2_AGENT_READY');wait('role=launcher width=1024 height=768 maximized=1 activated=1')
    port.sendall(b'A2_TEST\n');wait('A2_TEST_RESULT unit=0 before=134 real=0',300);wait('A2_SHADOW_ORIGINAL_UNCHANGED');wait('A2_REAL_PAM_BACKEND_PASS');shot('backend-complete')
    click_ack('ZUNO_DESKTOP PAGE id=0',356,740);click_ack('role=settings width=800 height=680 maximized=0 activated=1',460,740);key_ack('role=settings width=1024 height=768 maximized=1','f10');shot('settings-maximized');key_ack('role=launcher width=1024 height=768 maximized=1 activated=1','esc')
    fresh('LOCK_MAPPED',lambda:chord(q,'meta_l','l'));shot('locked');typing('wrong123');fresh('AUTH_DENIED',lambda:q.key('ret'));q.key('esc');typing('M12LoginPassword42');fresh('AUTH_SUCCESS',lambda:q.key('ret'));shot('unlocked')
    port.sendall(b'SHUTDOWN\n');p.wait(timeout=120);assert p.returncode==0
   s=text();assert 'A2_TEST_RESULT unit=0 before=134 real=0' in s and s.count('Assertion')==1
   before,after=s.split('A2_BEFORE_RESULT=134',1)
   assert 'A2_CASE_PASS real-pam-one-session-across-locks' in before and 'recvline(c)=="BYE"' in before and 'A2_CASE_PASS denied-unlock-does-not-poison-session-cleanup' not in before
   assert 'A2_CASE_PASS denied-unlock-does-not-poison-session-cleanup' in after
   (E/f'{a}-runtime.json').write_text(json.dumps({'result':'verified','command':cmd,'controller':'acknowledged press; unchanged guest binaries; no OS input fix claim','backend':'native real PAM session-owner prototype, external diagnostic tools only','GUI_regression':'Home, Settings/maximize and original PAM lock/denial/unlock after private test binds removed','serial_sha256':hashlib.sha256(log.read_bytes()).hexdigest()},indent=2)+'\n');print('A21_QEMU_PASS',a,flush=True)
  finally:
   if 'p' in locals() and p.poll() is None and q:
    try:shot('failure');q.execute('system_powerdown');p.wait(timeout=30)
    except Exception:q.execute('quit');p.wait(timeout=10)
   if port:port.close()
   if q:q.close()
