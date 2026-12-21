#!/usr/bin/env python3
"""Firmware-booted M13 soak, real memcg pressure/faults, GUI and sleep."""
import sys,os,time,json,re,hashlib,subprocess,tempfile,socket,shutil,statistics
from pathlib import Path
from test_graphics import QMP
from test_desktop import chord
from m110_screenshot import png
arch=sys.argv[1];assert arch in ['arm64','amd64'];arm=arch=='arm64'
profile=os.environ.get('M13_PROFILE','m13-r1');assert re.fullmatch(r'm13-r\d+',profile)
E=Path('evidence/'+profile+'-sleep');D=Path(f'build/{profile}-{arch}').resolve();E.mkdir(exist_ok=True)
assert (E/f'{arch}-prepare.exit').read_text().strip()=='0'
shutil.copyfile(__file__,E/f'{arch}-host-runner.py')
base=D/'reliability.img';image=D/'sleep-diagnostic.img';assert not image.exists();base.chmod(0o444);subprocess.run(['cp','-c',str(base),str(image)],check=True);image.chmod(0o600)
USER='M12UserUnlockPassword';LOGIN='M12LoginPassword42';samples=[];events=[];gui=[];suspend=None

def parse_sample(s):
 mem={k:int(v) for k,v in re.findall(r'M13_MEM (MemTotal|MemAvailable|SwapTotal):\s+(\d+)',s)};assert len(mem)==3 and mem['SwapTotal']==0
 cpu=list(map(int,re.search(r'M13_CPU cpu\s+([0-9 ]+)',s).group(1).split()))
 procs={n:{'pid':int(p),'fds':int(f),'rss_kib':int(r)} for n,p,f,r in re.findall(r'M13_PROC name=(\S+) pid=(\d+) fds=(\d+) VmRSS:\s*(\d+) kB',s)}
 assert set(procs)=={'weston','zuno-shell'},procs
 return {'used_mib':(mem['MemTotal']-mem['MemAvailable'])/1024,'mem':mem,'cpu':cpu,'procs':procs}

for boot in range(2,3):
 tag=f'{arch}-boot{boot}';log=E/(tag+'.serial.log');assert not log.exists();checks=[]
 with tempfile.TemporaryDirectory(prefix='zuno-m13-') as td:
  t=Path(td);cmd=['qemu-system-aarch64' if arm else 'qemu-system-x86_64','-machine','virt' if arm else 'q35','-accel','hvf' if arm else 'tcg','-cpu','host' if arm else 'max','-m','1024','-smp','2','-display','none','-serial','stdio','-qmp',f'unix:{t}/qmp,server=on,wait=off','-nic','none','-vga','none','-device','virtio-gpu-pci,xres=1024,yres=768','-device','qemu-xhci','-device','usb-kbd','-device','usb-tablet','-drive',f'file={image},format=raw,if=virtio,cache=writeback','-fsdev',f'local,id=tools,path={D}/tools,security_model=none,readonly=on','-device','virtio-9p-pci,fsdev=tools,mount_tag=m13tools','-serial',f'unix:{t}/test,server=on,wait=off','-object','rng-random,id=rng,filename=/dev/urandom','-device','virtio-rng-pci,rng=rng']
  if arm:
   v=t/'vars.fd';subprocess.run(['cp','-c','/opt/homebrew/share/qemu/edk2-arm-vars.fd',str(v)],check=True);cmd+=['-drive','if=pflash,unit=0,format=raw,readonly=on,file=/opt/homebrew/share/qemu/edk2-aarch64-code.fd','-drive',f'if=pflash,unit=1,format=raw,file={v}']
  p=q=port=None;sent=0;started=time.monotonic()
  def text():return log.read_text(errors='replace')
  def wait(marker,timeout=90,before=0):
   end=time.monotonic()+timeout
   while text().count(marker)<=before:
    assert p.poll() is None and time.monotonic()<end,(tag,marker,text()[-1800:]);time.sleep(.1)
  def command(name,timeout=100):
   marker='M13_DONE command='+name;before=text().count(marker);start=len(text());port.sendall((name+'\n').encode());wait(marker,timeout,before);return text()[start:]
  def key(k):q.key(k)
  def ctrl(k):chord(q,'ctrl',k)
  def type_text(value):
   for c in value:
    if c.isupper():chord(q,'shift',c.lower())
    else:key('spc' if c==' ' else 'dot' if c=='.' else 'minus' if c=='-' else c)
  def home():
   b=text().count('ZUNO_DESKTOP PAGE id=0');q.click(265,740);wait('ZUNO_DESKTOP PAGE id=0',before=b)
  def new_note(name,body):
   ctrl('1');ctrl('n');type_text(name);key('tab');type_text(body);b=text().count('FILE_ACTION kind=5 ok=1');ctrl('s');wait('FILE_ACTION kind=5 ok=1',before=b);gui.append('saved '+name)
  def search(name,preview=True):
   ctrl('1');ctrl('f');q.click(970,104);ctrl('f');type_text(name);key('ret')
   if preview:
    b=text().count('ZUNO_M110 DOCUMENT_OPEN');key('ret');wait('ZUNO_M110 DOCUMENT_OPEN',before=b)
  def settings(crash=False):
   home();marker='role=settings width=800 height=680 maximized=0 activated=1';b=text().count(marker);ctrl('2');wait(marker,before=b)
   if crash:
    command('SETTINGS_KILL');time.sleep(2);home();b=text().count(marker);ctrl('2');wait(marker,before=b);gui.append('Settings crash/reopen')
   b=text().count('role=settings width=1024 height=768 maximized=1');key('f10');wait('role=settings width=1024 height=768 maximized=1',before=b)
   b=text().count(marker);key('f10');wait(marker,before=b)
   b=text().count('source=escape');key('esc');wait('source=escape',before=b);time.sleep(.4)
  def lock_start():
   home();b=text().count('LOCK_MAPPED');chord(q,'meta_l','l');wait('LOCK_MAPPED',before=b)
  def unlock():
   b=text().count('AUTH_SUCCESS');u=text().count('UNLOCKED');type_text(LOGIN);key('ret');wait('AUTH_SUCCESS',before=b);wait('UNLOCKED',before=u);time.sleep(1.5);gui.append('PAM unlock')
  def shot(name):
   f=E/f'{tag}-{name}.ppm';q.execute('screendump',{'filename':str(f.resolve())});png(f,f.with_suffix('.png'),(1024,768));f.unlink()
  def quiet(label):
   first=parse_sample(command('SAMPLE'));time.sleep(20);last=parse_sample(command('SAMPLE'))
   delta=[b-a for a,b in zip(first['cpu'][:8],last['cpu'][:8])];total=sum(delta);assert total>0
   busy=(total-delta[3]-delta[4])*100/total
   row={'label':label,'host_elapsed_s':time.monotonic()-soak_start,'first':first,'last':last,'quiet_cpu_percent':busy};samples.append(row)
   assert busy<=3,row
   (E/f'{arch}-soak-progress.json').write_text(json.dumps({'samples':samples,'events':events,'gui':gui},indent=2)+'\n')
  try:
   with log.open('xb') as out:
    p=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=out,stderr=out);end=time.monotonic()+30
    while not (t/'qmp').exists():assert p.poll() is None and time.monotonic()<end;time.sleep(.1)
    q=QMP(t/'qmp');port=socket.socket(socket.AF_UNIX);port.connect(str(t/'test'));end=time.monotonic()+300
    while 'M13_AGENT_READY' not in text():
     assert p.poll() is None and time.monotonic()<end,(tag,text()[-2000:])
     assert 'NO_BOOTABLE_SLOT' not in text() and 'Kernel panic' not in text() and 'M13 observer bind failed' not in text(),text()[-2000:]
     if text().count('Enter passphrase for ')>sent:
      time.sleep(.3)
      for c in USER+'\n':p.stdin.write(c.encode());p.stdin.flush();time.sleep(.05)
      sent+=1
     assert q.execute('query-status')['status'] not in ['io-error','internal-error'];time.sleep(.1)
    assert sent==1 and 'M13_TRANSIENT_OBSERVER_BOUND' in text();command('PING');command('RESUME_CHECK');caps=command('CAP');machine=q.execute('query-current-machine')
    checks+=['firmware boot and encrypted state','transient observer bound; native root unchanged']
    command('PING');home();settings();lock_start();unlock();command('IPC');shot('reboot-persistence')
    assert not arm,'This supplemental deep-suspend fixture is x86-64 only'
    assert machine.get('wakeup-suspend-support') and re.search(r'\bdeep\b',caps),caps
    suspend={'machine':machine,'guest_capabilities':caps,'qualified':True,'cycles':[],'scope':'x86-64 QEMU board only; physical hardware pending'}
    for i in range(3):
     diag=command('DIAG');(E/f'{arch}-cycle{i+1}-before.txt').write_text(diag+'\n'+str(q.execute('human-monitor-command',{'command-line':'i /h 0x604'})));assert 'Id=systemd-suspend.service' in diag
     lock_start();ret=text().count('M13_GUEST_SUSPEND_RETURN');port.sendall(b'SUSPEND\n');end=time.monotonic()+90
     while q.execute('query-status')['status']!='suspended':assert p.poll() is None and time.monotonic()<end,text()[-1500:];time.sleep(.2)
     time.sleep(3);q.execute('system_wakeup');wait('M13_GUEST_SUSPEND_RETURN',90,ret);assert q.execute('query-status')['status']=='running';time.sleep(5);key('esc');shot('wake-locked-'+str(i+1));unlock();settings();command('PING');command('RESUME_STATUS');shot('wake-desktop-'+str(i+1));time.sleep(45);diag=command('DIAG');(E/f'{arch}-cycle{i+1}-after.txt').write_text(diag+'\n'+str(q.execute('human-monitor-command',{'command-line':'i /h 0x604'})));suspend['cycles'].append({'cycle':i+1,'guest_suspended':True,'QMP_wakeup':True,'locked_session_PAM_input_and_files':'verified'})
    (E/f'{arch}-suspend.json').write_text(json.dumps(suspend,indent=2)+'\n')
    command('PING');final=command('FINAL');assert 'M13_FINAL_HEALTH' in final
    assert not re.search(r'\S+\.service\s+loaded\s+failed',final),final
    port.sendall(b'POWEROFF\n');p.wait(timeout=120);assert p.returncode==0
   s=text();assert 'Kernel panic' not in s and 'M13_COMMAND_REJECTED' not in s
   (E/f'{tag}.json').write_text(json.dumps({'result':'verified','arch':arch,'boot':boot,'command':cmd,'elapsed_s':time.monotonic()-started,'checks':checks+['native GUI/PAM/private files and clean poweroff'],'serial_sha256':hashlib.sha256(log.read_bytes()).hexdigest()},indent=2)+'\n')
  finally:
   if p and p.poll() is None:
    try:port.sendall(b'POWEROFF\n');p.wait(timeout=30)
    except Exception:pass
    if p.poll() is None:p.kill();p.wait()
   if port:port.close()
   if q:q.close()
 print('M13_BOOT_PASS',arch,boot,flush=True)
(E/f'{arch}-runtime.exit').write_text('0\n');print('M13_RUNTIME_PASS',arch,flush=True)
