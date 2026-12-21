from pathlib import Path
import subprocess,tempfile,time,json,sys,hashlib,socket,re,base64
class Monitor:
 def __init__(self,p): self.p=p
 def command(self,s): self.p.stdin.write((s+'\n').encode()); self.p.stdin.flush(); time.sleep(.15)
 def key(self,name): self.command('sendkey '+name)
 def execute(self,name,args=None):
  if name=='screendump': self.command('screendump '+args['filename'])
  elif name=='system_powerdown': self.command('system_powerdown')
  else: raise RuntimeError(name)
def chord(q,*names): q.command('sendkey '+'-'.join(names))
from m110_screenshot import png
arch,case,revision=sys.argv[1:];assert arch in ['arm64','amd64'] and case in ['normal','cold'];arm=arch=='arm64';E=Path('evidence/c3-r1');media_root=Path(__import__('os').environ.get('C3_MEDIA_ROOT','build'));D=(media_root/('c2-r1-'+arch)/('media-'+revision)).resolve();image=D/('export-installed.img' if case=='normal' else 'export-recovered.img');image.chmod(0o600);assert image.stat().st_mode&0o077==0;expected_slot='A' if case=='normal' else 'B';log=E/(arch+'-'+case+'-'+revision+'.serial.log');attempt=1
while log.exists():log=E/(arch+'-'+case+'-'+revision+'-retry'+str(attempt)+'.serial.log');attempt+=1
keys=json.loads(Path('config/c2-credentials.local.json').read_text())[arch]
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
with tempfile.TemporaryDirectory(prefix='abcut-',dir='/private/tmp') as td:
 t=Path(td);cmd=['qemu-system-aarch64' if arm else 'qemu-system-x86_64','-machine','virt' if arm else 'q35','-accel','hvf' if arm else 'tcg','-cpu','host' if arm else 'max','-m','1024','-smp','2','-display','none','-serial',f'file:{log}','-monitor','stdio','-nic','none','-vga','none','-device','virtio-gpu-pci,xres=1024,yres=768','-device','qemu-xhci','-device','usb-kbd','-device','usb-tablet','-drive',f'file={image},format=raw,if=virtio,cache=writeback','-object','rng-random,id=rng,filename=/dev/urandom','-device','virtio-rng-pci,rng=rng']
 if arm:
  v=t/'vars.fd';subprocess.run(['cp','-c','/opt/homebrew/share/qemu/edk2-arm-vars.fd',str(v)],check=True);cmd+=['-drive','if=pflash,unit=0,format=raw,readonly=on,file=/opt/homebrew/share/qemu/edk2-aarch64-code.fd','-drive',f'if=pflash,unit=1,format=raw,file={v}']
 p=q=port=None;sent=0;steps=[];snapshots={}
 def text():return log.read_text(errors='replace')
 def pump():
  global sent
  s=text();n=s.count('Enter passphrase for ')
  if n>sent:
   assert n==sent+1
   typing(keys['disk' if case=='normal' else 'recovery']);q.key('ret');sent=n
 def wait(marker,count=1,seconds=240):
  end=time.monotonic()+seconds
  while text().count(marker)<count:
   assert p.poll() is None and time.monotonic()<end and 'AB_AGENT_EXIT=1' not in text(),marker;pump();time.sleep(.1)
 def send(s):port.sendall((s+'\n').encode())
 def action(marker,fn,seconds=240):n=text().count(marker);fn();wait(marker,n+1,seconds)
 def typing(s):
  for c in s:
   if c.isupper():chord(q,'shift',c.lower())
   else:q.key({' ':'spc','.':'dot','-':'minus'}.get(c,c))
 def shot(label):
  time.sleep(1);f=E/f'{arch}-{case}-{revision}-{label}.ppm';q.execute('screendump',{'filename':str(f.resolve())});png(f,f.with_suffix('.png'),(1024,768));f.unlink()
 def login():
  n=text().count('ZUNO_M110 UNLOCKED');typing('M12LoginPassword42');action('AUTH_DENIED',lambda:q.key('ret'));q.key('esc');typing(keys['login']);action('LOGIN_ACTIVE',lambda:q.key('ret'));wait('ZUNO_M110 UNLOCKED',n+1)
  end=time.monotonic()+30
  while text().rfind('ZUNO_A22 FADE_IN_COMPLETE')<text().rfind('ZUNO_M110 UNLOCKED'):assert time.monotonic()<end;time.sleep(.1)
 def gui(label):
  login();action('ZUNO_DESKTOP PAGE id=1',lambda:chord(q,'ctrl','1'));chord(q,'ctrl','f');typing('c2-persistence.txt');wait('matches=1');q.key('ret');action('DOCUMENT_OPEN bytes=16',lambda:q.key('ret'));shot(label)
  q.key('esc');q.key('esc');action('LOCK_MAPPED',lambda:chord(q,'meta_l','l'));typing('wrong123');action('AUTH_DENIED',lambda:q.key('ret'));q.key('esc');n=text().count('ZUNO_M110 UNLOCKED');typing(keys['login']);action('LOGIN_ACTIVE',lambda:q.key('ret'));wait('ZUNO_M110 UNLOCKED',n+1)
  end=time.monotonic()+30
  while text().rfind('ZUNO_A22 FADE_IN_COMPLETE')<text().rfind('ZUNO_M110 UNLOCKED'):assert time.monotonic()<end;time.sleep(.1)
  n=text().count('GREETER_FRAME');chord(q,'alt','f');q.key('end');action('SESSION_LOGOUT',lambda:q.key('ret'));wait('GREETER_FRAME',n+1);wait('CLEANUP_COMPLETE')
 def checkpoint(label):
  action('AB_CHECK_END',lambda:send('CHECK'))
  start=len(text());action('AB_SNAP_END',lambda:send('SNAP'));s=text()[start:];rows={}
  for kind,mode,uid,gid,h,name in re.findall(r'AB_TREE (file|directory|other) (\d+) (\d+) (\d+) ([0-9a-f]{64}|-) ([A-Za-z0-9+/=]+)',s):rows[base64.b64decode(name).decode()]={'kind':kind,'mode':int(mode,8),'uid':int(uid),'gid':int(gid),'sha256':h}
  assert rows and set(rows)=={'c2-persistence.txt','.recent-files'};snapshots[label]=rows
  if len(snapshots)>1:assert rows==next(iter(snapshots.values())),'user tree changed'
 def boot(expected,previous=0,seconds=1200):
  wait('AB_AGENT_READY slot='+expected,previous+1,seconds);assert 'AB_PRIVACY_FAILED' not in text();steps.append('healthy '+expected)
 try:
  monitor_log=E/(arch+'-desktop-monitor-'+revision+'.log')
  with monitor_log.open('xb') as out:
   p=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);q=Monitor(p);wait('ZUNO_M9 HEALTHY slot='+expected_slot,seconds=1200);gui('ordinary-note')
   login();shot('before-power');chord(q,'alt','f');q.key('home');
   for _ in range(9):q.key('down')
   action('ZUNO_DESKTOP PAGE id=5',lambda:q.key('ret'));shot('power');q.key('home');q.key('right');q.key('right');q.key('ret');q.key('right');q.key('ret');p.wait(timeout=180);assert p.returncode==0
  s=text();assert all(v not in s for v in keys.values())
  assert 'reboot: Power down' in s and 'HEALTH_FAILED' not in s and 'C1_AGENT_READY' not in s and 'AB_AGENT_READY' not in s;image_sha=None
  for bad in ['status=11/SEGV','CLEANUP_FAILED','SESSION_END clean=0','BUG:']:assert bad not in s
  (E/(arch+'-'+case+'-'+revision+'-runtime.json')).write_text(json.dumps({'result':'verified','arch':arch,'case':case,'expected_healthy_slot':expected_slot,'revision':revision,'command':cmd,'steps':steps,'unlock_prompts':sent,'user_tree_snapshots':snapshots,'serial_sha256':sha(log),'controller_sha256':sha(Path(__file__)),'secrets_not_logged':True,'ordinary_root_without_QA_agent':True,'clean_shutdown':True,'actual_VM_stop':False,'physical_power_loss':False,'cut_image_sha256':image_sha,'boundary':'independently provisioned A or independently header-recovered B; no QA agent','test_fdatasync_before_stop':False,'QA_sync_before_stop':False},indent=2)+'\n');print('C3_RESCUED_A_DESKTOP_PASS',arch,case,flush=True)
 finally:
  if p and p.poll() is None:
   if q:
    try:q.execute('system_powerdown');p.wait(timeout=30)
    except Exception:pass
   if p.poll() is None:p.terminate();p.wait(timeout=15)
  if port:port.close()
  if q:q.close()
