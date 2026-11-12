#!/usr/bin/env python3
"""M7 actual guest-input workflow; QEMU integration harness, no runtime dependency."""
import argparse,base64,hashlib,io,json,os,re,statistics,subprocess,tempfile,time,zipfile
from pathlib import Path
from test_graphics import REPO,QMP,png_from_ppm,samples
from test_desktop import chord
from audit_graphics import scanout_pixels

def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def normalize(raw):return '\n'.join(re.sub(r'^.*?\b(?:boot-evidence|windows-workflow|weston|wine64|wineserver64)\[\d+\]: ','',x) for x in raw.replace('\r','').splitlines())
def dialog_visible(p):
 data=scanout_pixels(p);return sum(data[i:i+3]==bytes((245,245,245)) for i in range(0,len(data),3))>120000
def run(image,out,label):
 out.mkdir(parents=True,exist_ok=True);log=out/f'{label}.serial.log';result=out/f'{label}.json'
 if log.exists() or result.exists():raise ValueError('existing evidence')
 subprocess.run([str(REPO/'target/release/zuno'),'verify',str(image)],check=True)
 start=time.monotonic();runner=digest(Path(__file__));shots={};load=os.getloadavg()
 with tempfile.TemporaryDirectory(prefix='zuno-m7-',dir='/tmp') as tmp:
  sock=Path(tmp)/'qmp.sock'
  cmd=['qemu-system-x86_64','-accel','tcg','-smp','2','-m','1024','-display','none','-serial','stdio','-qmp',f'unix:{sock},server=on,wait=off','-nic','none','-no-reboot','-snapshot','-machine','q35','-cpu','max','-vga','none','-device','virtio-gpu-pci','-device','qemu-xhci,id=xhci','-device','usb-kbd','-device','usb-tablet','-drive',f'file={image.resolve()}/rootfs.ext4,format=raw,if=virtio','-kernel',str(image/'vmlinuz'),'-initrd',str(image/'initrd.img'),'-append','root=/dev/vda rw console=ttyS0 loglevel=4 zuno.m7=verify']
  proc=None;q=None
  def read():return log.read_text(errors='replace')
  def wait(marker,timeout=240):
   until=time.monotonic()+timeout
   while time.monotonic()<until:
    text=read()
    if marker in text:return text
    if 'M7_ERROR' in text or 'Kernel panic' in text or 'Fontconfig error:' in text:raise RuntimeError('guest failure '+str(log))
    if proc.poll() is not None:raise RuntimeError('guest exited')
    time.sleep(.1)
   raise TimeoutError(marker)
  def shot(phase):
   time.sleep(.5);p=out/f'{label}-{phase}.ppm';q.execute('screendump',{'filename':str(p.resolve())});shots[phase]=png_from_ppm(p,p.with_suffix('.png'));p.unlink()
  try:
   with log.open('xb') as stream:
    proc=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=stream,stderr=stream)
    until=time.monotonic()+15
    while not sock.exists():
     if time.monotonic()>until:raise TimeoutError('QMP')
     time.sleep(.05)
    q=QMP(sock);wait('M7_READY uptime=');shot('launcher');wait('M7_INPUT_BEGIN');gui_observed=time.monotonic()-start;shot('windows')
    q.click(80,152);q.click(25,66);time.sleep(3);shot('add-dialog')
    if not dialog_visible(out/f'{label}-add-dialog.png'):raise ValueError('Add dialog did not open')
    chord(q,'ctrl','a')
    for c in 'result.zip':q.key('dot' if c=='.' else c)
    q.key('tab');q.key('tab');q.key('end');time.sleep(.5);shot('zip-dialog');q.key('ret');time.sleep(3);shot('saved');q.click(1008,16)
    wait('M7_REOPEN_READY');time.sleep(2);shot('reopened');q.click(1008,16);wait('M7_WORKFLOW_END');shot('final')
    proc.terminate();proc.wait(timeout=5)
   row=dict(label=label,host_gui_observation_seconds=gui_observed,host_loadavg_before=load,host_loadavg_after=os.getloadavg(),screenshots=shots,command=cmd,runner_sha256=runner,helper_sha256=digest(REPO/'scripts/test_graphics.py'),input_helper_sha256=digest(REPO/'scripts/test_desktop.py'),image_manifest_sha256=digest(image/'SHA256SUMS'),serial_sha256=digest(log))
   row.update(validate(log.read_text()));result.write_text(json.dumps(row,indent=2)+'\n');print(json.dumps({k:row[k] for k in ['label','memory_mib','compat_pss_mib']}),flush=True);return row
  finally:
   if q:q.close()
   if proc and proc.poll() is None:proc.kill();proc.wait()

def validate(raw):
 t=normalize(raw)
 if 'M7_GUEST arch=x86_64' not in t or 'zunoos-root: clean' not in t or 'fsck not present' in t:raise ValueError('architecture/fsck')
 if any(x in t for x in ['M7_ERROR','Kernel panic','Fontconfig error:']):raise ValueError('guest failure')
 phases={};idle={}
 for p,settle in [('M7',29.9),('M7_WARM',9.9),('M7_UNINSTALL',9.9),('M7_RECOVERY',9.9)]:
  phases[p],idle[p]=samples(t,p,settle)
  if idle[p]<95 or max(x['ram_mib'] for x in phases[p])>650:raise ValueError('resource gate')
 mem={p:statistics.median(x['ram_mib'] for x in v) for p,v in phases.items()}
 if mem['M7_RECOVERY']-mem['M7']>32:raise ValueError('cleanup memory growth')
 pss=re.findall(r'M7_COMPAT_PSS phase=(\w+) processes=(\d+) kib=(\d+)',t)
 if len(pss)!=3 or pss[0][0]!='warm' or not 0<int(pss[0][2])<=524288 or pss[1]!=('uninstall','0','0') or pss[2]!=('recovery','0','0'):raise ValueError('process cleanup/PSS')
 required=['M7_PROTECTED_INPUTS_EXIST document=1 native_state=1','M7_PREFIX_BEGIN','M7_PREFIX_READY','M7_ISOLATION uid=992 z_drive=absent native_documents=denied native_state=denied','M7_INSTALL_BEGIN','M7_INSTALLED','M7_GUI_LAUNCH','M7_NATIVE_WAYLAND pid=','M7_NAMESPACE_ISOLATION_OK','M7_INPUT_BEGIN','M7_SAVED','M7_ROUNDTRIP_OK','M7_REOPEN_LAUNCH','M7_REOPEN_READY','M7_REOPEN_CLOSED','M7_UNINSTALL_BEGIN','M7_UNINSTALL_REGISTRY_ABSENT','M7_REMOVED_APP_LAUNCH_DENIED','M7_UNINSTALLED','M7_USER_DATA_PRESERVED','M7_PREFIX_RESET_OK','M7_WORKFLOW_END']
 for s in required:
  if len(re.findall(re.escape(s)+r'(?![A-Za-z_])',t))!=1:raise ValueError('missing/duplicate '+s)
 positions=[t.index(s) for s in required if s not in ['M7_NATIVE_WAYLAND pid=','M7_NAMESPACE_ISOLATION_OK']]
 if positions!=sorted(positions):raise ValueError('workflow ordering')
 if 'reg: Unable to find the specified registry key' not in t or r'wine: failed to open "C:\\7-Zip\\7zFM.exe"' not in t:raise ValueError('uninstall negative response')
 if '7-Zip 26.06 (x64)' not in t or not re.search(r'DisplayVersion\s+REG_SZ\s+26\.06(?:\s|$)',t) or 'Everything is Ok' not in t:raise ValueError('Windows version/archive command')
 pe=re.findall(r'M7_PE_HEADER file=(\S+) offset=(\d+) hex=(\S+)',t)
 if len(pe)!=3 or {x[0] for x in pe}!={'7zFM.exe','7z.exe','Uninstall.exe'} or any(x[2]!='504500006486' for x in pe):raise ValueError('Windows x64 binaries')
 for x in ['User=zuno-windows','PrivateNetwork=yes','PrivateTmp=yes','ProtectSystem=strict','ProtectHome=yes','NoNewPrivileges=yes','AF_UNIX','AF_NETLINK','Result=success','ExecMainStatus=0']:
  if x not in t:raise ValueError('isolation/status '+x)
 failed=re.search(r'M7_FAILED_UNITS_BEGIN\s*(.*?)M7_FAILED_UNITS_END',t,re.S)
 if not failed or failed[1].strip():raise ValueError('failed units')
 m=re.search(r'M7_ARCHIVE_BASE64_BEGIN\s*([A-Za-z0-9+/=\s]+)M7_ARCHIVE_BASE64_END',t)
 if not m:raise ValueError('archive artifact missing')
 data=base64.b64decode(re.sub(r'\s','',m[1]),validate=True);expected='ZunoOS M7 Windows archive round trip\r\nUTF-8: café\r\n'.encode()
 with zipfile.ZipFile(io.BytesIO(data)) as z:
  if z.namelist()!=['sample.txt'] or z.testzip() is not None or z.read('sample.txt')!=expected:raise ValueError('independent ZIP roundtrip')
 ah=hashlib.sha256(data).hexdigest();dh=hashlib.sha256(expected).hexdigest()
 if 'M7_USER_DATA_PRESERVED archive_sha256='+ah not in t or t.count(dh)<2:raise ValueError('document preservation/digests')
 processes=re.findall(r'M7_PROCESS phase=warm pid=(\d+) comm=(\S+)\n(.*?)M7_PROCESS_END',t,re.S)
 if not processes or len(processes)!=int(pss[0][1]):raise ValueError('process records')
 for pid,comm,block in processes:
  if not re.search(r'^Uid:\s+992\s+992\s+992\s+992$',block,re.M) or not re.search(r'^NoNewPrivs:\s+1$',block,re.M) or not re.search(r'^CapEff:\s+0+$',block,re.M):raise ValueError('process privilege')
 sizes={k:int(re.search(rf'M7_{k}_KIB=(\d+)',t)[1]) for k in ['APP','PREFIX','RESIDUAL_PREFIX']}
 return dict(memory_mib=mem,idle_cpu_percent=idle,samples=phases,compat_pss_mib=int(pss[0][2])/1024,pss_target_met=int(pss[0][2])<=131072,compat_processes=int(pss[0][1]),sizes_kib=sizes,archive_sha256=ah,document_sha256=dh,archive_bytes=len(data),wine_diagnostics=re.findall(r'^.*(?:err:|wine: failed).*$',t,re.M))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('image',type=Path);p.add_argument('output',type=Path);p.add_argument('label');a=p.parse_args();run(a.image,a.output,a.label)
