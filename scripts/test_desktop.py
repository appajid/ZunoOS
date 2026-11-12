#!/usr/bin/env python3
"""M6 desktop workflow through actual guest keyboard/pointer input and scanouts."""
import argparse,hashlib,json,os,re,statistics,subprocess,tempfile,time
from pathlib import Path
from test_graphics import REPO,QMP,png_from_ppm,samples
from audit_graphics import scanout_pixels

def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def normalize(raw):return '\n'.join(re.sub(r'^.*?\b(?:boot-evidence|zuno-settings|zuno-app-runtime|zuno-picker|zuno-shell|weston|shell-probe)\[\d+\]: ','',x) for x in raw.replace('\r','').splitlines())
def chord(q,*names):
 for name in names:q.execute('input-send-event',{'events':[{'type':'key','data':{'down':True,'key':{'type':'qcode','data':name}}}]});time.sleep(.08)
 for name in reversed(names):q.execute('input-send-event',{'events':[{'type':'key','data':{'down':False,'key':{'type':'qcode','data':name}}}]});time.sleep(.08)
def switch_minimized(q):
 q.execute('input-send-event',{'events':[{'type':'key','data':{'down':True,'key':{'type':'qcode','data':'alt'}}}]})
 time.sleep(.1);q.key('tab');q.key('tab')
 q.execute('input-send-event',{'events':[{'type':'key','data':{'down':False,'key':{'type':'qcode','data':'alt'}}}]});time.sleep(.2)
def move(q,x,y):q.execute('input-send-event',{'events':[{'type':'abs','data':{'axis':'x','value':round(x*32767/1023)}},{'type':'abs','data':{'axis':'y','value':round(y*32767/767)}}]})
def drag(q,x,y,dx,dy):
 move(q,x,y);time.sleep(.2);q.execute('input-send-event',{'events':[{'type':'btn','data':{'down':True,'button':'left'}}]});time.sleep(.2)
 for step in [1,2,3]:move(q,x+dx*step/3,y+dy*step/3);time.sleep(.12)
 q.execute('input-send-event',{'events':[{'type':'btn','data':{'down':False,'button':'left'}}]});time.sleep(.4)
def geometry(p,width=800,height=680):
 data=scanout_pixels(p);xs=[];ys=[]
 for y in range(0,400):
  for x in range(1024):
   i=(y*1024+x)*3;r,g,b=data[i:i+3]
   if 243<=r<=246 and 212<=g<=216 and 207<=b<=211:xs.append(x);ys.append(y)
 if not xs or max(xs)-min(xs)<45 or max(ys)-min(ys)<45:raise ValueError('window close control not visible')
 return dict(x=min(xs)-(width-92),y=min(ys)-32,width=width,height=height)

def run(arch,image,out,label,smoke=False):
 out.mkdir(parents=True,exist_ok=True);log=out/f'{arch}-{label}.serial.log';result=out/f'{arch}-{label}.json'
 if log.exists() or result.exists():raise ValueError('existing evidence')
 subprocess.run([str(REPO/'target/release/zuno'),'verify',str(image)],check=True)
 runner=digest(Path(__file__));helper=digest(REPO/'scripts/test_graphics.py');load=os.getloadavg();start=time.monotonic()
 with tempfile.TemporaryDirectory(prefix='zuno-m6-',dir='/tmp') as tmp:
  sock=Path(tmp)/'qmp.sock';cmd=['qemu-system-x86_64' if arch=='amd64' else 'qemu-system-aarch64','-accel','tcg','-smp','2','-m','1024','-display','none','-serial','stdio','-qmp',f'unix:{sock},server=on,wait=off','-nic','none','-no-reboot','-snapshot','-machine','q35' if arch=='amd64' else 'virt','-cpu','max' if arch=='amd64' else 'cortex-a72','-vga','none','-device','virtio-gpu-pci','-device','qemu-xhci,id=xhci','-device','usb-kbd','-device','usb-tablet','-drive',f'file={image.resolve()}/rootfs.ext4,format=raw,if=virtio','-kernel',str(image/'vmlinuz'),'-initrd',str(image/'initrd.img'),'-append',f'root=/dev/vda rw console={"ttyS0" if arch=="amd64" else "ttyAMA0"} loglevel=4'+('' if smoke else ' zuno.m6=verify')]
  process=None;qmp=None
  def read():return log.read_text(errors='replace').replace('\r','')
  def wait(marker,timeout=180,count=1):
   until=time.monotonic()+timeout
   while time.monotonic()<until:
    text=read()
    if (bool(marker(text)) if callable(marker) else text.count(marker)>=count):return text
    if any(s in text for s in ['M6_ERROR','ZUNO_M6 ERROR','Kernel panic','Fontconfig error:','not able to start /usr/lib/zunoos/zuno-shell',"launching '/usr/libexec/weston-keyboard'"]):raise RuntimeError('guest failure '+str(log))
    if process.poll() is not None:raise RuntimeError('QEMU exited')
    time.sleep(.05)
   raise TimeoutError(str(marker))
  shots={}
  def shot(stage):
   time.sleep(.35);ppm=out/f'{arch}-{label}-{stage}.ppm';qmp.execute('screendump',{'filename':str(ppm.resolve())});h=png_from_ppm(ppm,ppm.with_suffix('.png'));ppm.unlink();shots[stage]=h;return ppm.with_suffix('.png')
  def regex(pattern,count=1):return wait(lambda t:len(re.findall(pattern,t))>=count)
  try:
   with log.open('xb') as output:
    process=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=output,stderr=output)
    until=time.monotonic()+15
    while not sock.exists():
     if time.monotonic()>until:raise TimeoutError('QMP')
     time.sleep(.05)
    qmp=QMP(sock);regex(r'ZUNO_M6 FRAME mono=[\d.]+ width=720 height=480');host_frame=time.monotonic()-start
    if not smoke:wait('M6_INPUT_BEGIN')
    shot('launcher');qmp.key('ret');regex(r'ZUNO_M6 FRAME mono=[\d.]+ width=800 height=680')
    wait('reduced_motion=0 commits=0');qmp.key('f10');wait('role=settings width=1024 height=768 maximized=1');qmp.key('spc');wait('reduced_motion=1 commits=1');shot('maximized')
    qmp.key('f10');wait('role=settings width=800 height=680 maximized=0');qmp.key('m');regex(r'FOCUS_LEAVE mono=[\d.]+ role=settings');shot('minimized')
    switch_minimized(qmp);regex(r'FOCUS_ENTER mono=[\d.]+ role=settings',2);qmp.key('f10');regex(r'role=settings width=1024 height=768 maximized=1',2)
    qmp.key('o');wait('M5_PICKER_REQUEST');regex(r'FOCUS_ENTER mono=[\d.]+ role=picker');time.sleep(.3);qmp.key('ret');wait('FILE_READ opened=1');switch_minimized(qmp);regex(r'FOCUS_ENTER mono=[\d.]+ role=settings',3);shot('document')
    if not smoke:wait('M6_WARM_END',60)
    offset=len(read());qmp.key('f10');wait(lambda t:'role=settings width=800 height=680 maximized=0' in t[offset:])
    before=geometry(shot('normal'));dx=25 if before['x']+825<1024 else -25;dy=20 if before['y']+700<768 else -20
    drag(qmp,before['x']+280,before['y']+55,dx,dy);moved=geometry(shot('moved'))
    if abs(moved['x']-before['x']-dx)>2 or abs(moved['y']-before['y']-dy)>2:raise ValueError('window move failed')
    offset=len(read());drag(qmp,moved['x']+790,moved['y']+670,-160,-80)
    text=wait(lambda t:bool(re.search(r'CONFIGURE mono=[\d.]+ role=settings width=(\d+) height=(\d+) maximized=0',t[offset:])))
    sizes=re.findall(r'CONFIGURE mono=[\d.]+ role=settings width=(\d+) height=(\d+) maximized=0',text[offset:]);w,h=map(int,sizes[-1]);shot('resized')
    if not 640<=w<790 or not 600<=h<670:raise ValueError('window resize failed')
    qmp.key('esc');regex(r'LOGOUT mono=[\d.]+ source=escape');switch_minimized(qmp);regex(r'FOCUS_ENTER mono=[\d.]+ role=launcher',2)
    if not smoke:wait('M6_RELAUNCH_BEGIN',30)
    qmp.key('ret');wait('RESTORE opened=1 grant=none');regex(r'ZUNO_M6 FRAME mono=[\d.]+ width=800 height=680',3)
    wait('reduced_motion=1 commits=0');qmp.key('spc');wait('reduced_motion=0 commits=1')
    if not smoke:wait('M6_RECOVERY_END',60)
    qmp.key('f10');regex(r'role=settings width=1024 height=768 maximized=1',3);shot('reopened');qmp.click(960,60);regex(r'LOGOUT mono=[\d.]+ source=pointer');switch_minimized(qmp);regex(r'FOCUS_ENTER mono=[\d.]+ role=launcher',3)
    qmp.key('tab');qmp.key('ret');wait('M6_SHELL_ACTION action=stop ok=true');regex(r'SHELL_REPLY ok=1',3);shot('final-launcher')
    if not smoke:wait('M6_WORKFLOW_END',30)
    process.terminate();process.wait(timeout=5)
    row=dict(arch=arch,label=label,smoke=smoke,host_frame_seconds=host_frame,host_loadavg_before=load,host_loadavg_after=os.getloadavg(),screenshots=shots,move_before=before,move_after=moved,move_delta=[dx,dy],resize=[w,h],command=cmd,serial_sha256=digest(log),runner_sha256=runner,helper_sha256=helper,image_manifest_sha256=digest(image/'SHA256SUMS'))
    if not smoke:row.update(validate(log.read_text(),arch))
    result.write_text(json.dumps(row,indent=2)+'\n');print(json.dumps(row if smoke else {k:row[k] for k in ['arch','label','memory_mib','frame_seconds']}),flush=True);return row
  finally:
   if qmp:qmp.close()
   if process and process.poll() is None:process.kill();process.wait()

def validate(raw,arch):
 t=normalize(raw)
 if f'M6_GUEST arch={"x86_64" if arch=="amd64" else "aarch64"}' not in t or 'zunoos-root: clean' not in t or 'fsck not present' in t:raise ValueError('architecture/filesystem')
 if any(x in t for x in ['M6_ERROR','ZUNO_M6 ERROR','Kernel panic','Fontconfig error:']):raise ValueError('guest failure')
 phases={};idle={}
 for phase,settle in [('M6',59.9),('M6_WARM',9.9),('M6_RECOVERY',9.9)]:
  phases[phase],idle[phase]=samples(t,phase,settle)
  if idle[phase]<95 or max(x['ram_mib'] for x in phases[phase])>500:raise ValueError('resource gate')
 mem={k:statistics.median(x['ram_mib'] for x in v) for k,v in phases.items()}
 if max(mem.values())-mem['M6']>32:raise ValueError('phase growth')
 proc={}
 for phase,role,pid,body in re.findall(r'M6_PROCESS phase=(\w+) role=([\w-]+) pid=(\d+)\n(.*?)M6_PROCESS_END',t,re.S):
  uid=int(re.search(r'^Uid:\s+(\d+)',body,re.M)[1]);threads=int(re.search(r'^Threads:\s+(\d+)',body,re.M)[1]);pss=int(re.search(r'^Pss:\s+(\d+)',body,re.M)[1])
  expected={'zuno-shell':996,'weston':996,'zuno-platform':995,'zuno-app-runtime':0,'zuno-settings':993}
  if role not in expected or uid!=expected[role] or threads!=1 or pss<=0:raise ValueError('process identity or threads')
  if role in ['zuno-shell','zuno-settings'] and pss>32768 or role=='zuno-app-runtime' and pss>8192:raise ValueError('PSS budget')
  if (phase,role) in proc:raise ValueError('duplicate process')
  proc[phase,role]=dict(pid=int(pid),uid=uid,threads=threads,pss_kib=pss)
 expected={(p,r) for p in ['idle','warm','recovery'] for r in ['zuno-shell','weston','zuno-platform','zuno-app-runtime']}|{(p,'zuno-settings') for p in ['warm','recovery']}
 if set(proc)!=expected:raise ValueError('process coverage')
 for role in ['zuno-shell','weston','zuno-platform','zuno-app-runtime']:
  if len({proc[p,role]['pid'] for p in ['idle','warm','recovery']})!=1:raise ValueError('infrastructure restarted')
 first,second=proc['warm','zuno-settings']['pid'],proc['recovery','zuno-settings']['pid']
 if first==second:raise ValueError('Settings did not relaunch')
 if f'M6_FIRST_CLOSED pid={first} state=1' not in t or f'M6_SECOND_APP old={first} new={second} state=1' not in t:raise ValueError('cleanup/restore proof')
 connected=re.findall(r'zuno-settings\[(\d+)\]: ZUNO_M6 CONNECTED .* uid=993',raw)
 if list(map(int,connected))!=[first,second]:raise ValueError('app restarted during minimize or wrong app')
 probes=set(re.findall(r'M5_PROBE_DENIED uid=(\d+) request=(.*)',t))
 if probes!={(str(u),req) for u in [993,994] for req in ['LAUNCH 1','STOP 1']}|{('996','LAUNCH 2'),('996','STOP 2')}:raise ValueError('launcher authorization coverage')
 if sorted(re.findall(r'M6_SHELL_ROLE_DENIED uid=(\d+)',t))!=['993','996']:raise ValueError('privileged shell role proof')
 actions=re.findall(r'WINDOW_REQUEST mono=[\d.]+ action=(\w+)',t)
 if actions!=['maximize','restore','minimize','maximize','restore','move','resize','maximize']:raise ValueError('window workflow incomplete')
 maximized=re.findall(r'CONFIGURE mono=[\d.]+ role=settings width=1024 height=768 maximized=1',t)
 restored=re.findall(r'CONFIGURE mono=[\d.]+ role=settings width=800 height=680 maximized=0',t)
 if len(maximized)<3 or len(restored)<3:raise ValueError('compositor geometry missing')
 if len(re.findall(r'FOCUS_ENTER mono=[\d.]+ role=settings',t))<4 or len(re.findall(r'FOCUS_ENTER mono=[\d.]+ role=launcher',t))<3:raise ValueError('focus workflow missing')
 applied=[tuple(map(int,x)) for x in re.findall(r'IPC_APPLIED mono=[\d.]+ epoch=(\d+) revision=(\d+) reduced_motion=(\d+) commits=(\d+)',t)]
 if len(applied)!=2 or applied[0][0]!=applied[1][0] or [x[1:] for x in applied]!=[(3,1,1),(4,0,1)]:raise ValueError('acknowledged settings state')
 if not re.search(rf'M4_STATE epoch={applied[0][0]} revision=4 reduced_motion=0',t):raise ValueError('independent state read')
 if re.findall(r'LOGOUT mono=[\d.]+ source=(\w+)',t)!=['escape','pointer']:raise ValueError('window closes')
 if len(re.findall(r'M6_SHELL_ACTION action=restart ok=true',t))!=2 or t.count('M6_SHELL_ACTION action=stop ok=true')!=1 or t.count('SHELL_REPLY ok=1')!=3:raise ValueError('launcher actions')
 for x in ['M6_DOCUMENT_FDS_CLOSED phase=warm','M6_DOCUMENT_FDS_CLOSED phase=recovery','M6_WORKFLOW_END','ActiveState=inactive','Result=success','ExecMainStatus=0','ZUNO_M5 RESTORE opened=1 grant=none','ZUNO_M5 FILE_READ opened=1','M5_PORTAL_GRANTED file=welcome.txt readonly=1']:
  if x not in t:raise ValueError('missing '+x)
 if not re.search(r'FILE_READ opened=1 bytes=\d+ readonly=1 fd_closed=1',t):raise ValueError('file grant mode')
 for path in ['/var/lib/zuno-documents/'+f for f in ['welcome.txt','private.txt','link.txt']]:
  if len(re.findall(r'OUTSIDE_DENIED path='+re.escape(path)+r' errno=(?:1|13)\b',t))!=1:raise ValueError('outside grant denial')
 failed=re.search(r'M6_FAILED_UNITS_BEGIN\s*(.*?)M6_FAILED_UNITS_END',t,re.S)
 if not failed or failed[1].strip():raise ValueError('failed units')
 if max(map(int,re.findall(r' buffers=(\d+)',t)))>4:raise ValueError('window buffer bound')
 frame=float(re.search(r'ZUNO_M6 FRAME mono=([\d.]+) width=720 height=480',t)[1]);ready=float(re.search(r'M6_READY uptime=([\d.]+)',t)[1])
 if not 0<frame<=ready+.1:raise ValueError('first launcher frame order')
 return dict(frame_seconds=frame,samples=phases,memory_mib=mem,cpu_idle_percent=idle,processes={f'{p}:{r}':v for (p,r),v in proc.items()},settings_epoch=applied[0][0],settings_writes=2,file_reads=1,outside_denials=3,launcher_denials=6,shell_role_denials=2)

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('arch',choices=['amd64','arm64']);p.add_argument('image',type=Path);p.add_argument('output',type=Path);p.add_argument('label');p.add_argument('--smoke',action='store_true');a=p.parse_args();run(a.arch,a.image,a.output,a.label,a.smoke)
