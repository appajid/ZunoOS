#!/usr/bin/env python3
import argparse,json,subprocess,time,tempfile,socket,hashlib
from pathlib import Path
from test_graphics import QMP
from m110_screenshot import png
p=argparse.ArgumentParser();p.add_argument('arch',choices=['arm64','amd64']);p.add_argument('--run',type=int,choices=[5],required=True);a=p.parse_args();arm=a.arch=='arm64';E=Path('evidence/m11');D=Path('build/m11-timer-amd64').resolve();assert not arm;raw=D/'root.qcow2';assert raw.is_file() and str(raw).startswith('/Volumes/Macintosh HD2/ZunoOS/build/')
A=Path('/private/tmp/zuno-m11-active');A.mkdir(exist_ok=True);raw.chmod(0o444);overlay=A/f'{a.arch}-run{a.run}.qcow2';assert not overlay.exists();subprocess.run(['qemu-img','create','-f','qcow2','-F','qcow2','-b',str(raw),str(overlay)],check=True,stdout=subprocess.DEVNULL)
if arm:
 evid=A/f'{a.arch}-run{a.run}-evidence.qcow2';subprocess.run(['qemu-img','create','-f','qcow2','-F','raw','-b',str(D/'evidence.vfat'),str(evid)],check=True,stdout=subprocess.DEVNULL)
log=E/f'{a.arch}-serial-run{a.run}.serial.log';assert not log.exists();checks=[];shots={};proc=None;q=None;port=None
with tempfile.TemporaryDirectory(prefix='zuno-m11-') as t:
 t=Path(t);cmd=['qemu-system-aarch64' if arm else 'qemu-system-x86_64','-machine','virt' if arm else 'q35','-accel','hvf' if arm else 'tcg','-cpu','host' if arm else 'max','-m','1024','-smp','2','-display','none','-serial','stdio','-qmp',f'unix:{t}/qmp,server=on,wait=off','-nic','none','-no-reboot','-vga','none','-device','virtio-gpu-pci,xres=1024,yres=768','-device','qemu-xhci','-device','usb-kbd','-device','usb-tablet','-drive',f'file={overlay},format=qcow2,if=virtio,cache=writeback','-object','rng-random,id=entropy,filename=/dev/urandom','-device','virtio-rng-pci,rng=entropy','-device','virtio-serial-pci','-chardev',f'socket,id=test,path={t}/test,server=on,wait=off','-device','virtserialport,chardev=test,name=org.zunoos.test']
 if arm:cmd+=['-kernel',str(D/'vmlinuz'),'-initrd',str(D/'initrd.img'),'-append','root=/dev/vda rw console=ttyAMA0 loglevel=4','-drive',f'file={evid},format=qcow2,if=virtio']
 def read():return log.read_text(errors='replace')
 def wait(marker,seconds=240):
  end=time.monotonic()+seconds
  while marker not in read():
   if 'M11_COMPAT_ERROR' in read():port.sendall(b'APP_DIAGNOSTICS\n');time.sleep(2);raise AssertionError('compatibility probe failed; inspect serial')
   assert proc.poll() is None and time.monotonic()<end,marker;time.sleep(.1)
  checks.append(marker)
 def send(s):port.sendall((s+'\n').encode())
 def combo(*keys):
  for down,seq in [(True,keys),(False,keys[::-1])]:
   q.execute('input-send-event',{'events':[{'type':'key','data':{'down':down,'key':{'type':'qcode','data':k}}} for k in seq]});time.sleep(.15)
 def type_text(s):
  for c in s:
   if c.isupper():combo('shift',c.lower())
   elif c in ':+':combo('shift','semicolon' if c==':' else 'equal')
   else:q.key({' ':'spc','.':'dot','-':'minus','\\':'backslash'}.get(c,c))
 def shot(name):
  time.sleep(1);p=E/f'{a.arch}-serial-run{a.run}-{name}.ppm';q.execute('screendump',{'filename':str(p.resolve())});shots[p.with_suffix('.png').name]=png(p,p.with_suffix('.png'),(1024,768));p.unlink()
 try:
  with log.open('xb') as f:
   proc=subprocess.Popen(cmd,stdout=f,stderr=f,stdin=subprocess.DEVNULL);end=time.monotonic()+20
   while not (t/'qmp').exists():assert time.monotonic()<end;time.sleep(.05)
   q=QMP(t/'qmp');port=socket.socket(socket.AF_UNIX);port.connect(str(t/'test'));wait('M11_AGENT_READY');wait('ZUNO_M8 FRAME');wait('M8_INVENTORY_SAVED');send('APP_RESOURCES');time.sleep(.3);q.click(490,350);wait('ZUNO_DESKTOP PAGE id=4');wait('ZUNO_DESKTOP CONTROL_REPLY ok=1');time.sleep(.2);q.click(90,330);wait('M11_PREPARED',240);send('APP_VERIFY');q.click(240,330);wait('M11_GUI_LAUNCH');time.sleep(10 if arm else 25);shot('window');send('APP_RESOURCES');time.sleep(30);send('APP_RESOURCES');time.sleep(60);send('APP_RESOURCES');time.sleep(30);send('APP_RESOURCES');shot('settled-window');send('APP_FOOTPRINT');wait('M11_FOOTPRINT_END');print('M11_PROBE_WINDOW_CAPTURED',a.arch,flush=True)
   gate=E/f'{a.arch}-serial-run{a.run}.exercise';end=time.monotonic()+600
   sequence=0;actions=[]
   while not gate.exists():
    assert time.monotonic()<end,'visual review / diagnostic command deadline'
    command_file=E/f'{a.arch}-serial-run{a.run}.command{sequence+1}.json'
    if command_file.exists():
     steps=json.loads(command_file.read_text());assert len(steps)<=20
     for step in steps:
      if 'click' in step:q.click(*step['click'])
      elif 'combo' in step:combo(*step['combo'])
      elif 'wait' in step:assert 0<=step['wait']<=30;time.sleep(step['wait'])
      elif 'shot' in step:
       import re;assert re.fullmatch('[a-z0-9-]+',step['shot']);shot(step['shot'])
      elif 'resources' in step:send('APP_RESOURCES');time.sleep(.5)
      else:raise AssertionError('unknown diagnostic action')
     sequence+=1;actions.append(steps);(E/f'{a.arch}-serial-run{a.run}.command{sequence}.done').write_text('done\n')
    time.sleep(.2)
   (E/f'{a.arch}-serial-run{a.run}-diagnostic-actions.json').write_text(json.dumps(actions,indent=2)+'\n')
   combo('ctrl','end');type_text('Saved by Notepad++');combo('ctrl','alt','s');time.sleep(3);shot('save-dialog');combo('ctrl','a');type_text('D:\\saved-note.txt');q.key('ret');time.sleep(4);shot('saved');combo('alt','f4');wait('M11_GUI_EXIT action=launch');send('APP_VERIFY');send('REOPEN');wait('M11_GUI_LAUNCH action=reopen');time.sleep(6 if arm else 15);shot('reopened');combo('alt','f4');wait('M11_GUI_EXIT action=reopen');q.click(520,330);wait('M11_PROFILE_REMOVED');send('APP_RESOURCES');send('APP_VERIFY');time.sleep(1);send('POWEROFF');proc.wait(timeout=120);assert proc.returncode==0
  (E/f'{a.arch}-serial-run{a.run}.json').write_text(json.dumps({'result':'GUI probe completed; independent audit required','arch':a.arch,'checks':checks,'screenshots':shots,'serial_sha256':hashlib.sha256(log.read_bytes()).hexdigest(),'command':cmd},indent=2)+'\n');print('M11_PROBE_WORKFLOW_COMPLETED',a.arch,flush=True)
 finally:
  if proc and proc.poll() is None:
   try:
    if port:send('APP_DIAGNOSTICS');send('POWEROFF');proc.wait(timeout=40)
   except (OSError,subprocess.TimeoutExpired):pass
   if proc.poll() is None:proc.kill();proc.wait()
  if q:q.close()
  if port:port.close()

# Completed test overlays move to HD2 only after shutdown and byte-identical readback.
if proc and proc.returncode==0 and (E/f'{a.arch}-serial-run{a.run}.json').exists():
 def digest(p):
  h=hashlib.sha256()
  with p.open('rb') as f:
   while b:=f.read(1024*1024):h.update(b)
  return h.hexdigest()
 copies=[]
 for src in [overlay]+([evid] if arm else []):
  dst=D/src.name;assert not dst.exists();subprocess.run(['cp',str(src),str(dst)],check=True);h=digest(src);assert digest(dst)==h
  subprocess.run(['qemu-img','check',str(dst)],check=True,stdout=subprocess.DEVNULL)
  copies.append({'temporary_ssd':str(src),'retained_hd2':str(dst),'container_sha256':h})
 (E/f'{a.arch}-serial-run{a.run}-retention.json').write_text(json.dumps(copies,indent=2)+'\n')
 print('M11_OVERLAYS_RETAINED_ON_HD2',a.arch,a.run,flush=True)
