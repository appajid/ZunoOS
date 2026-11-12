#!/usr/bin/env python3
"""M5 full guest lifecycle and trusted file-picker verification."""
import argparse,hashlib,json,os,re,statistics,subprocess,tempfile,time
from pathlib import Path
from test_graphics import REPO,QMP,png_from_ppm,samples

def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def normalize(raw):
 return '\n'.join(re.sub(r'^.*?\b(?:boot-evidence|zuno-settings|zuno-app-runtime|zuno-picker)\[\d+\]: ','',line) for line in raw.replace('\r','').splitlines())
def validate(raw,arch):
 t=normalize(raw)
 if f'M5_GUEST arch={"x86_64" if arch=="amd64" else "aarch64"}' not in t or 'zunoos-root: clean' not in t or 'fsck not present' in t:raise ValueError('architecture or filesystem')
 if any(x in t for x in ['M5_ERROR','ZUNO_M5 ERROR','Kernel panic','Fontconfig error:']):raise ValueError('guest error')
 phases={};idle={}
 for phase,settle in [('M5',59.9),('M5_WARM',9.9),('M5_RECOVERY',9.9)]:
  phases[phase],idle[phase]=samples(t,phase,settle)
  if idle[phase]<95 or max(x['ram_mib'] for x in phases[phase])>500:raise ValueError('resource gate')
 mem={k:statistics.median(x['ram_mib'] for x in v) for k,v in phases.items()}
 if max(mem.values())-mem['M5']>20:raise ValueError('phase growth')
 proc={}
 for phase,role,pid,body in re.findall(r'M5_PROCESS phase=(\w+) role=([\w-]+) pid=(\d+)\n(.*?)M5_PROCESS_END',t,re.S):
  uid=int(re.search(r'^Uid:\s+(\d+)',body,re.M)[1]);threads=int(re.search(r'^Threads:\s+(\d+)',body,re.M)[1]);pss=int(re.search(r'^Pss:\s+(\d+)',body,re.M)[1])
  if pss<=0:raise ValueError('invalid PSS')
  if threads!=1 or uid!={'zuno-app':993,'zuno-platform':995,'zuno-portal':0,'zuno-session':996}[role]:raise ValueError('identity or threads')
  if (phase,role) in proc:raise ValueError('duplicate process')
  if role=='zuno-portal' and pss>8192 or role=='zuno-app' and pss>24576:raise ValueError('process PSS gate')
  proc[phase,role]=dict(pid=int(pid),uid=uid,threads=threads,pss_kib=pss)
 if set(proc)!={(p,r) for p in ['idle','warm','recovery'] for r in ['zuno-app','zuno-platform','zuno-portal','zuno-session']}:raise ValueError('missing process sample')
 if proc['idle','zuno-app']['pid']!=proc['warm','zuno-app']['pid'] or proc['warm','zuno-app']['pid']==proc['recovery','zuno-app']['pid']:raise ValueError('lifecycle PID')
 for role in ['zuno-platform','zuno-portal','zuno-session']:
  if len({proc[p,role]['pid'] for p in ['idle','warm','recovery']})!=1:raise ValueError('infrastructure restarted')
 probes=re.findall(r'M5_PROBE_DENIED uid=(\d+) request=(.*)',t)
 expected={(str(u),req) for u in [993,994] for req in ['SELECT welcome.txt','OPEN 2','OPEN /var/lib/zuno-documents/private.txt']}
 expected|={('994','OPEN 1'),('996','SELECT private.txt')}
 if set(probes)!=expected or len(probes)!=8 or 'M5_LIFECYCLE_DENIED uid=994' not in t:raise ValueError('authorization coverage')
 reads=re.findall(r'ZUNO_M5 FILE_READ opened=(\d+) bytes=(\d+) readonly=1 fd_closed=1',t)
 if [int(a) for a,b in reads]!=[1,2] or not all(0<int(b)<=80 for a,b in reads):raise ValueError('descriptor proof')
 denied=re.findall(r'ZUNO_M5 OUTSIDE_DENIED path=(\S+) errno=(\d+)',t)
 for path in ['/var/lib/zuno-documents/'+f for f in ['welcome.txt','private.txt','link.txt']]:
  if sum(p==path and int(e) in [1,13] for p,e in denied)!=2:raise ValueError('outside grant proof')
 for marker in ['M5_INSTALL idempotent=0','M5_INSTALL idempotent=1','M5_PORTAL_CANCEL','ZUNO_M5 NO_GRANT','M5_PORTAL_REVOKED client-exit','M5_FINAL_RESTORED','M5_LOGOUT_CHECK_END','M5_CONTRACT_REJECTED permission','M5_CONTRACT_REJECTED symlink','M5_CONTRACT_REJECTED digest','M5_DOCUMENT_FDS_CLOSED phase=warm','M5_DOCUMENT_FDS_CLOSED phase=recovery','ActiveState=inactive','Result=success','ExecMainStatus=0']:
  if marker not in t:raise ValueError('missing '+marker)
 if len(re.findall(r'M5_PORTAL_GRANTED file=welcome.txt readonly=1',t))!=2:raise ValueError('grant count')
 if [(int(n),int(clean)) for n,pid,clean in re.findall(r'M5_CYCLE n=(\d+) pid=(\d+) cleaned=(\d+)',t)]!=[(1,1),(2,1),(3,1)]:raise ValueError('cleanup cycles')
 m=re.search(r'M5_RESTORED old=(\d+) new=(\d+) state=1 grant=none',t)
 if not m or m[1]==m[2] or int(m[1])!=proc['idle','zuno-app']['pid']:raise ValueError('restore proof')
 if [int(n) for n in re.findall(r'ZUNO_M5 RESTORE opened=(\d+) grant=none',t) if int(n)!=0]!=[1]*5:raise ValueError('durable state')
 failed=re.search(r'M5_FAILED_UNITS_BEGIN\s*(.*?)M5_FAILED_UNITS_END',t,re.S)
 if not failed or failed[1].strip():raise ValueError('failed units')
 if max(map(int,re.findall(r' buffers=(\d+)',t)))>2:raise ValueError('buffer budget')
 frame=float(re.search(r'ZUNO_M5 FRAME mono=([\d.]+)',t)[1]);ready=float(re.search(r'M5_READY uptime=([\d.]+)',t)[1])
 if not 0<frame<=ready+.1:raise ValueError('first frame order')
 return dict(frame_seconds=frame,samples=phases,memory_mib=mem,cpu_idle_percent=idle,processes={f'{p}:{r}':v for (p,r),v in proc.items()},grants=2,outside_denials=6,authorization_probes=8,cleanup_cycles=3)

def run(arch,image,out,label):
 out.mkdir(parents=True,exist_ok=True);log=out/f'{arch}-{label}.serial.log';result=out/f'{arch}-{label}.json'
 if log.exists() or result.exists():raise ValueError('existing evidence')
 subprocess.run([str(REPO/'target/release/zuno'),'verify',str(image)],check=True)
 runner=digest(Path(__file__));helper=digest(REPO/'scripts/test_graphics.py')
 with tempfile.TemporaryDirectory(prefix='zuno-m5-',dir='/tmp') as tmp:
  sock=Path(tmp)/'qmp.sock'
  cmd=['qemu-system-x86_64' if arch=='amd64' else 'qemu-system-aarch64','-accel','tcg','-smp','2','-m','1024','-display','none','-serial','stdio','-qmp',f'unix:{sock},server=on,wait=off','-nic','none','-no-reboot','-snapshot','-machine','q35' if arch=='amd64' else 'virt','-cpu','max' if arch=='amd64' else 'cortex-a72','-vga','none','-device','virtio-gpu-pci','-device','qemu-xhci,id=xhci','-device','usb-kbd','-device','usb-tablet','-drive',f'file={image.resolve()}/rootfs.ext4,format=raw,if=virtio','-kernel',str(image/'vmlinuz'),'-initrd',str(image/'initrd.img'),'-append',f'root=/dev/vda rw console={"ttyS0" if arch=="amd64" else "ttyAMA0"} loglevel=4 zuno.m5=verify']
  process=None;qmp=None;load=os.getloadavg();start=time.monotonic()
  def wait(marker,timeout=180,count=1):
   until=time.monotonic()+timeout
   while time.monotonic()<until:
    t=log.read_text(errors='replace').replace('\r','')
    if t.count(marker)>=count:return t
    if any(s in t for s in ['M5_ERROR','ZUNO_M5 ERROR','Failed to start zuno','Kernel panic','Fontconfig error:']):raise RuntimeError('guest failed '+str(log))
    if process.poll() is not None:raise RuntimeError('QEMU exited')
    time.sleep(.05)
   raise TimeoutError(marker)
  def shot(stage):
   time.sleep(.3);ppm=out/f'{arch}-{label}-{stage}.ppm';qmp.execute('screendump',{'filename':str(ppm.resolve())});h=png_from_ppm(ppm,ppm.with_suffix('.png'));ppm.unlink();return h
  try:
   with log.open('xb') as output:
    process=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=output,stderr=output)
    until=time.monotonic()+15
    while not sock.exists():
     if time.monotonic()>until:raise TimeoutError('QMP')
     time.sleep(.05)
    qmp=QMP(sock);wait('ZUNO_M5 FRAME');host_frame=time.monotonic()-start
    wait('M5_INPUT_BEGIN');shots={'before':shot('before')}
    qmp.key('o');wait('M5_PICKER_REQUEST');wait('ZUNO_M5 FRAME',count=2);shots['picker']=shot('picker')
    qmp.key('ret');wait('FILE_READ opened=1');shots['opened']=shot('opened')
    qmp.key('o');wait('M5_PICKER_REQUEST',count=2);wait('ZUNO_M5 FRAME',count=3);qmp.key('esc');wait('M5_PORTAL_CANCEL')
    wait('M5_RESTORED',90);shots['restored']=shot('restored')
    qmp.key('o');wait('M5_PENDING_STOP');wait('M5_FINAL_RESTORED',90)
    qmp.key('o');wait('M5_PICKER_REQUEST',count=4);wait('ZUNO_M5 FRAME',count=10);qmp.click(160,350);wait('FILE_READ opened=2')
    wait('M5_RECOVERY_END',60);shots['recovery']=shot('recovery');qmp.key('esc');wait('M5_LOGOUT_CHECK_END',30)
    process.terminate();process.wait(timeout=5)
    row=validate(log.read_text(),arch);row.update(arch=arch,label=label,screenshots=shots,command=cmd,host_frame_seconds=host_frame,host_loadavg_before=load,host_loadavg_after=os.getloadavg(),serial_sha256=digest(log),runner_sha256=runner,helper_sha256=helper,image_manifest_sha256=digest(image/'SHA256SUMS'))
    result.write_text(json.dumps(row,indent=2)+'\n');print(json.dumps({k:row[k] for k in ['arch','label','frame_seconds','memory_mib']}),flush=True);return row
  finally:
   if qmp:qmp.close()
   if process and process.poll() is None:process.kill();process.wait()
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('arch',choices=['amd64','arm64']);p.add_argument('image',type=Path);p.add_argument('output',type=Path);p.add_argument('label');a=p.parse_args();run(a.arch,a.image,a.output,a.label)
