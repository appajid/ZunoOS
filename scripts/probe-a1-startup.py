"""Focused, ordinary ARM cold input rechecks after the full baseline stops."""
from pathlib import Path
import subprocess,tempfile,time,socket,json,hashlib,sys
from test_graphics import QMP
from m110_screenshot import png
ROOT=Path(__file__).resolve().parents[1];E=ROOT/'evidence/a1-startup-r1';D=ROOT/'build/a1-startup-r1-arm64'
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
 subprocess.run([sys.executable,'scripts/start-storage-builder.py','--check-storage'],cwd=ROOT,check=True)
 ref=json.loads((ROOT/'evidence/a1-r2/a1-r2-arm64-readback.json').read_text());source=Path(ref['path']);assert sha(source)==ref['sha256']
 D.mkdir(exist_ok=False);E.mkdir(exist_ok=False)
 cases=[]
 for n in range(1,4):
  image=D/f'cold-{n}.img';subprocess.run(['cp','-c',str(source),str(image)],check=True);image.chmod(0o600);cases.append(image)
 results=[]
 for n,image in enumerate(cases,1):
  log=E/f'cold-{n}.serial.log';events=[]
  with tempfile.TemporaryDirectory(prefix='zuno-a1-probe-') as td:
   t=Path(td);v=t/'vars.fd';subprocess.run(['cp','-c','/opt/homebrew/share/qemu/edk2-arm-vars.fd',str(v)],check=True)
   cmd=['qemu-system-aarch64','-machine','virt','-accel','hvf','-cpu','host','-m','1024','-smp','2','-display','none','-serial','stdio','-qmp',f'unix:{t}/qmp,server=on,wait=off','-nic','none','-vga','none','-device','virtio-gpu-pci,xres=1024,yres=768','-device','qemu-xhci','-device','usb-kbd','-device','usb-tablet','-drive',f'file={image},format=raw,if=virtio,cache=writeback','-object','rng-random,id=rng,filename=/dev/urandom','-device','virtio-rng-pci,rng=rng','-drive','if=pflash,unit=0,format=raw,readonly=on,file=/opt/homebrew/share/qemu/edk2-aarch64-code.fd','-drive',f'if=pflash,unit=1,format=raw,file={v}']
   at=cmd.index('-object');cmd[at:at]=['-device','virtio-serial-pci','-chardev',f'socket,id=test,path={t}/test,server=on,wait=off','-device','virtserialport,chardev=test,name=org.zunoos.test']
   q=None
   def text():return log.read_text(errors='replace')
   def wait(marker,seconds=120):
    end=time.monotonic()+seconds
    while marker not in text():assert p.poll() is None and time.monotonic()<end,marker;time.sleep(.1)
   def shot(label):
    f=E/f'cold-{n}-{label}.ppm';q.execute('screendump',{'filename':str(f)});png(f,f.with_suffix('.png'),(1024,768));f.unlink()
   def click(x,y,hold=.15):
    q.execute('input-send-event',{'events':[{'type':'abs','data':{'axis':'x','value':0}},{'type':'abs','data':{'axis':'y','value':0}}]});time.sleep(.15)
    q.execute('input-send-event',{'events':[{'type':'abs','data':{'axis':'x','value':round(x*32767/1023)}},{'type':'abs','data':{'axis':'y','value':round(y*32767/767)}}]});time.sleep(.15)
    for down in [True,False]:
     q.execute('input-send-event',{'events':[{'type':'btn','data':{'down':down,'button':'left'}}]});events.append({'time':time.monotonic(),'button_down':down,'x':x,'y':y});time.sleep(hold)
   with log.open('xb') as out:
    p=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=out,stderr=out)
    try:
     end=time.monotonic()+60
     while not (t/'qmp').exists():assert p.poll() is None and time.monotonic()<end;time.sleep(.1)
     q=QMP(t/'qmp');wait('Enter passphrase for ',1200)
     for c in 'M12UserUnlockPassword\n':p.stdin.write(c.encode());p.stdin.flush();time.sleep(.05)
     wait('ZUNO_M9 HEALTHY slot=A',180);wait('role=launcher width=1024 height=768');time.sleep(1)
     events.append({'time':time.monotonic(),'mice':q.execute('query-mice'),'status':q.execute('query-status')})
     q.key('f6');events.append({'time':time.monotonic(),'key':'f6','qmp_returned':True});time.sleep(1);shot('f6');q.key('esc');q.key('esc');events.append({'time':time.monotonic(),'keys':['esc','esc'],'qmp_returned':True});before=text().count('ZUNO_INPUT_MENU open=1');click(925,16)
     end=time.monotonic()+90
     while text().count('ZUNO_INPUT_MENU open=1')==before and time.monotonic()<end:time.sleep(.1)
     original=text().count('ZUNO_INPUT_MENU open=1')>before;shot('menu')
     recovery=None
     if not original:
      # Diagnostic variation only: hold the first Home button for one second.
      count=text().count('ZUNO_DESKTOP PAGE id=0');click(356,740,1);end=time.monotonic()+20
      while text().count('ZUNO_DESKTOP PAGE id=0')==count and time.monotonic()<end:time.sleep(.1)
      recovery=text().count('ZUNO_DESKTOP PAGE id=0')>count;shot('held-home')
     results.append({'case':n,'original_timing_menu_ack':original,'held_home_ack_if_needed':recovery,'command':cmd,'events':events})
    finally:
     if p.poll() is None and q:
      q.execute('system_powerdown')
      try:p.wait(timeout=40)
      except subprocess.TimeoutExpired:q.execute('quit');p.wait(timeout=10)
     if p.poll() is None:p.terminate();p.wait(timeout=10)
     if q:q.close()
   results[-1].update(serial_sha256=sha(log),qemu_exit=p.returncode,powerdown_complete='Power down' in text())
   assert p.returncode==0 and results[-1]['powerdown_complete']
   (E/f'cold-{n}.json').write_text(json.dumps(results[-1],indent=2)+'\n')
 readback=[]
 for image in cases:
  h=sha(image);assert sha(image)==h;image.chmod(0o444);readback.append({'path':str(image.resolve()),'bytes':image.stat().st_size,'sha256':h,'reads':2})
 assert sha(source)==ref['sha256']
 (E/'results.json').write_text(json.dumps({'result':'observed','source':ref,'cases':results,'readback':readback,'scope':'Three focused cold ARM64 ordinary input rechecks; not full baseline/persistence or root-cause proof'},indent=2)+'\n')
 print('A1_STARTUP_RECHECKS_DONE',flush=True)
if __name__=='__main__':main()
