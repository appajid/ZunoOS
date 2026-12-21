from pathlib import Path
import os,sys,subprocess,tempfile,time,socket,json,hashlib,re
from test_graphics import QMP
from test_desktop import chord
from m110_screenshot import png
def skin_text(s):
 # Existing Session::event adds a monotonic timestamp before the detail fields.
 # Normalize only that field for exact skin predicates; raw logs/hashes stay intact.
 return re.sub(r'(ZUNO_M8 SKIN_(?:PUBLISH|WINDOW|CHANGE)) mono=\d+\.\d+ ',r'\1 ',s)

arch=sys.argv[1];arm=arch=='arm64';E=Path('evidence/a1-r2');D=Path(f'build/a1-r2-{arch}').resolve()
while not (E/f'{arch}-cases-ready.exit').exists():time.sleep(3)
assert (E/f'{arch}-cases-ready.exit').read_text().strip()=='0'
for tag in ['normal-plain-r2','normal-persistence-r2']:
 mode=tag.removesuffix('-r2')
 cold=mode=='normal-persistence'
 log=E/f'{arch}-{tag}.serial.log';assert not log.exists();image=D/(('normal-plain-r2' if cold else tag)+'.img');assert image.stat().st_mode&0o200
 with tempfile.TemporaryDirectory(prefix='zuno-m147-normal-') as t:
  t=Path(t);cmd=['qemu-system-aarch64' if arm else 'qemu-system-x86_64','-machine','virt' if arm else 'q35','-accel','hvf' if arm else 'tcg','-cpu','host' if arm else 'max','-m','1024','-smp','2','-display','none','-serial','stdio','-qmp',f'unix:{t}/qmp,server=on,wait=off','-nic','none','-vga','none','-device','virtio-gpu-pci,xres=1024,yres=768','-device','qemu-xhci','-device','usb-kbd','-device','usb-tablet','-drive',f'file={image},format=raw,if=virtio,cache=writeback','-device','virtio-serial-pci','-chardev',f'socket,id=test,path={t}/test,server=on,wait=off','-device','virtserialport,chardev=test,name=org.zunoos.test','-object','rng-random,id=rng,filename=/dev/urandom','-device','virtio-rng-pci,rng=rng']
  if arm:
   v=t/'vars.fd';subprocess.run(['cp','-c','/opt/homebrew/share/qemu/edk2-arm-vars.fd',str(v)],check=True);cmd+=['-drive','if=pflash,unit=0,format=raw,readonly=on,file=/opt/homebrew/share/qemu/edk2-aarch64-code.fd','-drive',f'if=pflash,unit=1,format=raw,file={v}']
  p=q=port=None;sent=False
  def text():return skin_text(log.read_text(errors='replace'))
  def wait(marker,seconds=120):
   deadline=time.monotonic()+seconds
   while marker not in text():assert p.poll() is None and time.monotonic()<deadline,marker;time.sleep(.1)
  def fresh(marker,action):
   before=text().count(marker);action();deadline=time.monotonic()+90
   while text().count(marker)<=before:assert p.poll() is None and time.monotonic()<deadline,marker;time.sleep(.1)
  def click(x,y):
   q.execute('input-send-event',{'events':[{'type':'abs','data':{'axis':'x','value':0}},{'type':'abs','data':{'axis':'y','value':0}}]});time.sleep(.15);q.click(x,y)
  def type_text(value):
   for c in value:
    if c.isupper():chord(q,'shift',c.lower())
    else:q.key({' ':'spc','.':'dot','-':'minus'}.get(c,c))
  def shot(label):
   time.sleep(1);f=E/f'{arch}-{tag}-{label}.ppm';q.execute('screendump',{'filename':str(f.resolve())});png(f,f.with_suffix('.png'),(1024,768));f.unlink()
  try:
   with log.open('xb') as out:
    p=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=out,stderr=out)
    end=time.monotonic()+60
    while not (t/'qmp').exists():assert p.poll() is None and time.monotonic()<end;time.sleep(.1)
    q=QMP(t/'qmp');port=socket.socket(socket.AF_UNIX);port.connect(str(t/'test'));port.settimeout(.2)
    wait('Enter passphrase for ',1200)
    for c in 'M12UserUnlockPassword\n':p.stdin.write(c.encode());p.stdin.flush();time.sleep(.05)
    wait('ZUNO_M9 HEALTHY slot=A',180);wait('role=launcher width=1024 height=768 maximized=1 activated=1');time.sleep(1)
    fresh('ZUNO_DESKTOP PAGE id=0',lambda:click(356,740))
    if cold:
     wait('ZUNO_M103 LOADED light=1 wallpaper=1');wait('SKIN_PUBLISH light=1 ok=1')
    else:
     fresh('ZUNO_M103 APPEARANCE_OPEN',lambda:q.key('f7'))
     bright=mode=='normal-plain'
     fresh('ZUNO_M103 PREFERENCE kind=color light='+('1' if bright else '0'),lambda:q.key('l' if bright else 'd'))
     fresh('ZUNO_M103 PREFERENCE kind=wallpaper',lambda:click(300 if bright else 100,330))
     wait('SKIN_PUBLISH light='+('1' if bright else '0')+' ok=1')
     shot('skin-appearance');q.key('esc');shot('skin-home')
     for key,label in [('f5','quick'),('f8','activity'),('f9','recent'),('f1','guide'),('f4','trash')]:
      q.key(key);shot('skin-'+label);q.key('esc')
     for x,label in [(512,'network'),(564,'audio'),(616,'windows'),(668,'power')]:
      click(x,740);shot('skin-'+label);click(356,740)
     q.key('f3');shot('skin-notifications');q.key('esc')
    wait('ZUNO_INPUT_READY selected=0 layouts=6');wait('ZUNO_INPUT_REPLY ok=1 selected=0 durable=1')
    q.key('f6');shot('wallpaper-library')
    if not cold:
     q.key('home')
     for _ in range(9 if mode=='normal-plain' else 3):q.key('right')
     fresh('ZUNO_M151_WALLPAPER_SAVE id='+('9' if mode=='normal-plain' else '3')+' ok=1',lambda:q.key('ret'))
    q.key('esc');q.key('esc')
    for layout in ([2,0] if not cold else []):
     fresh('ZUNO_INPUT_MENU open=1',lambda:click(925,16));q.key('home')
     for _ in range(layout):q.key('down')
     fresh('ZUNO_INPUT_SELECTED id='+str(layout)+' saved=1',lambda:q.key('ret'))
    fresh('ZUNO_INPUT_MENU open=1',lambda:click(925,16));shot('compact-input-menu');q.key('esc')
    fresh('ZUNO_DESKTOP PAGE id=1',lambda:click(408,740))
    if not cold:
     chord(q,'ctrl','n');type_text('m1410-normal-note.txt');q.key('tab');type_text('saved without test agent');fresh('FILE_ACTION kind=5 ok=1',lambda:chord(q,'ctrl','s'))
    else:
     chord(q,'ctrl','f');type_text('m1410-normal-note.txt');wait('matches=1');q.key('ret');fresh('DOCUMENT_OPEN bytes=24',lambda:q.key('ret'));shot('persisted-note')
    fresh('ZUNO_M148 SYSTEM_OPEN',lambda:q.key('f12'));wait('ZUNO_M148 SYSTEM_SNAPSHOT valid=1');shot('system')
    if not cold:
     fresh('ZUNO_M1410 REPORT_SAVED ok=1 file=system-report-001.txt',lambda:click(600,560) if tag=='normal-flag' else q.key('s'));shot('report-saved')
    snap=text().count('ZUNO_M148 SYSTEM_SNAPSHOT');time.sleep(35);assert text().count('ZUNO_M148 SYSTEM_SNAPSHOT')==snap,'unexpected System polling'
    fresh('ZUNO_M148 SYSTEM_SNAPSHOT valid=1',lambda:q.key('r'));shot('system-refresh')
    q.key('tab');q.key('tab');fresh('ZUNO_M148 SYSTEM_RETURN page=1',lambda:q.key('ret'))
    chord(q,'ctrl','f');q.key('esc');chord(q,'ctrl','f');type_text('system-report-001.txt');wait('SEARCH bytes=21 matches=1');q.key('ret');fresh('ZUNO_M110 DOCUMENT_OPEN bytes=',lambda:q.key('ret'));shot('report-open')
    fresh('ZUNO_DESKTOP PAGE id=0',lambda:click(356,740));fresh('ZUNO_M148 SYSTEM_OPEN',lambda:(click(160,16),click(200,52)));fresh_count=text().count('ZUNO_M148 SYSTEM_SNAPSHOT valid=1');deadline=time.monotonic()+30
    while text().count('ZUNO_M148 SYSTEM_SNAPSHOT valid=1')<3:assert p.poll() is None and time.monotonic()<deadline;time.sleep(.1)
    shot('system-home');fresh('ZUNO_M148 SYSTEM_RETURN page=0',lambda:q.key('f12'));fresh('ZUNO_DESKTOP PAGE id=1',lambda:click(408,740))
    for snap in re.findall(r'ZUNO_M148 SYSTEM_SNAPSHOT valid=1 ([^\r\n]+)',text()):
     assert ('arch='+('aarch64' if arm else 'x86_64')) in snap and 'kernel=7.3.4-zuno-m12 version=v1 slot=A update=none source=-' in snap
    for bright152 in [True,False]:
     fresh('ZUNO_M103 APPEARANCE_OPEN',lambda:q.key('f7'))
     fresh('ZUNO_M103 PREFERENCE kind=color light='+str(int(bright152)),lambda:q.key('l' if bright152 else 'd'));q.key('esc')
     fresh('role=settings width=800 height=680 maximized=0 activated=1',lambda:click(460,740));wait('SKIN_WINDOW role=settings light='+str(int(bright152)));time.sleep(.5);wait('role=settings width=800 height=680 maximized=0 activated=1')
     fresh('ZUNO_INPUT_SETTINGS_OPEN source=ui',lambda:q.key('k'))
     for max152 in [False,True]:
      fresh('ZUNO_M152_SETTINGS_FOCUS index=0',lambda:q.key('home'))
      fresh('ZUNO_M152_SETTINGS_FOCUS index=6',lambda:chord(q,'shift','tab'))
      shot('reverse-tab-general-'+str(int(bright152))+'-'+str(int(max152)))
      for n152 in range(5,-1,-1):fresh('ZUNO_M152_SETTINGS_FOCUS index='+str(n152),lambda:chord(q,'shift','tab'))
      for n152 in list(range(1,7))+[0]:fresh('ZUNO_M152_SETTINGS_FOCUS index='+str(n152),lambda:q.key('tab'))
      fresh('ZUNO_M152_SETTINGS_FOCUS index=6',lambda:q.key('end'));q.key('ret')
      fresh('ZUNO_INPUT_SETTINGS_OPEN source=ui',lambda:q.key('k'))
      if not max152:fresh('role=settings width=1024 height=768 maximized=1',lambda:q.key('f10'))
      else:fresh('role=settings width=800 height=680',lambda:q.key('f10'))
     fresh('ZUNO_M152_SETTINGS_FOCUS index=0',lambda:q.key('home'))
     for n152 in [6,5,4,3]:fresh('ZUNO_M152_SETTINGS_FOCUS index='+str(n152),lambda:chord(q,'shift','tab'))
     fresh('ZUNO_INPUT_SELECTED id=3 saved=1',lambda:q.key('ret'))
     fresh('ZUNO_M152_SETTINGS_FOCUS index=0',lambda:q.key('home'));fresh('ZUNO_INPUT_SELECTED id=0 saved=1',lambda:q.key('ret'))
     q.key('esc');before152=text().count('FOCUS_ENTER');fresh('LOGOUT',lambda:q.key('esc'));deadline=time.monotonic()+30
     while text().count('FOCUS_ENTER')<=before152:assert p.poll() is None and time.monotonic()<deadline;time.sleep(.1)
    fresh('ZUNO_M103 APPEARANCE_OPEN',lambda:q.key('f7'));fresh('ZUNO_M103 PREFERENCE kind=color light=1',lambda:q.key('l'));q.key('esc')
    fresh('role=settings width=800 height=680 maximized=0 activated=1',lambda:click(460,740));wait('SKIN_WINDOW role=settings light=1');time.sleep(.5)
    fresh('M5_PICKER_REQUEST',lambda:q.key('o'));wait('role=picker');wait('SKIN_WINDOW role=picker light='+('0' if tag=='normal-flag' else '1'));time.sleep(1);picker_focus=text().count('FOCUS_ENTER');fresh('FILE_READ opened='+('2' if cold else '1'),lambda:q.key('ret'));deadline=time.monotonic()+30
    while text().count('FOCUS_ENTER')<=picker_focus:assert p.poll() is None and time.monotonic()<deadline;time.sleep(.1)
    shot('grant');launcher_focus=text().count('FOCUS_ENTER');fresh('LOGOUT',lambda:q.key('esc'));deadline=time.monotonic()+30
    while text().count('FOCUS_ENTER')<=launcher_focus:assert p.poll() is None and time.monotonic()<deadline;time.sleep(.1)
    fresh('LOCK_MAPPED',lambda:chord(q,'meta_l','l'));shot('skin-lock');type_text('wrong123');fresh('AUTH_DENIED',lambda:q.key('ret'));shot('denied');q.key('esc');type_text('M12LoginPassword42');fresh('AUTH_SUCCESS',lambda:q.key('ret'));shot('unlocked')
    try:b=port.recv(1)
    except socket.timeout:b=b''
    assert b==b'' and 'M12_AGENT_READY' not in text() and 'M147_DIAGNOSTIC_TOOLS' not in text()
    fresh('ZUNO_DESKTOP PAGE id=5',lambda:click(668,740));click(450,210);click(100,320);p.wait(timeout=120);assert p.returncode==0
   s=text();assert 'M12_AGENT_READY' not in s and 'M147_DIAGNOSTIC_TOOLS' not in s and 'Started zuno-m9-test.service' not in s
   assert s.count('AUTH_DENIED')==1 and s.count('AUTH_SUCCESS')==1 and 'BUG: finalizing a layer' not in s
   (E/f'{arch}-{tag}.json').write_text(json.dumps({'result':'verified','scope':'ordinary M15.2 reverse/forward Tab, General focus/activation, both schemes/restored/maximized Settings, Tamil/US selection, cold persistence; inherited native System/files/picker/PAM regression','M152_reverse_Tab_and_visible_General_focus':True,'skin_verified':True,'light':tag!='normal-flag','dimmed':tag!='normal-flag','report_reopened':True,'cold_persistence':cold,'QA_protocol_bytes':0,'serial_sha256':hashlib.sha256(log.read_bytes()).hexdigest(),'command':cmd,'RAM_measurement':'not taken on uninstrumented boot'},indent=2)+'\n')
   (E/f'{arch}-{tag}-runtime.exit').write_text('0\n');print('M147_NORMAL_PASS',arch,tag,flush=True)
  except BaseException:
   if p and p.poll() is None and q:
    try:shot('failure')
    except Exception:pass
   raise
  finally:
   if p and p.poll() is None:
    if q:
     q.execute('system_powerdown')
     try:p.wait(timeout=30)
     except subprocess.TimeoutExpired:q.execute('quit');p.wait(timeout=10)
   if port:port.close()
   if q:q.close()
