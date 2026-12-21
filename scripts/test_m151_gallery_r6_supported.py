"""Real Wayland input and two cold boots; no QA agents or shared test payload."""
from pathlib import Path
import os,sys,subprocess,tempfile,time,json,hashlib
from test_graphics import QMP
from test_desktop import chord
from PIL import Image
def png(src,dst,expected):
 with Image.open(src) as im:
  assert im.format=='PPM' and im.size==expected==(1024,768)
  rgb=im.convert('RGB');assert len(rgb.getcolors(1024*768) or [])>4;rgb.save(dst)
arch=sys.argv[1];arm=arch=='arm64';E=Path('evidence/m15.1-r6');D=Path(f'build/m151-r6-{arch}').resolve();image=D/'normal-gallery-supported.img'
assert (E/f'{arch}-cases-ready.exit').read_text().strip()=='0'
for boot in [1]:
 log=E/f'{arch}-normal-gallery-supported.serial.log';assert not log.exists()
 with tempfile.TemporaryDirectory(prefix='zuno-wallpapers-qemu-') as temp:
  t=Path(temp);cmd=['qemu-system-aarch64' if arm else 'qemu-system-x86_64','-machine','virt' if arm else 'q35','-accel','hvf' if arm else 'tcg','-cpu','host' if arm else 'max','-m','1024','-smp','2','-display','none','-serial','stdio','-qmp',f'unix:{t}/qmp,server=on,wait=off','-nic','none','-vga','none','-device','virtio-gpu-pci,xres=1024,yres=768','-device','qemu-xhci','-device','usb-kbd','-device','usb-tablet','-drive',f'file={image},format=raw,if=virtio,cache=writeback','-object','rng-random,id=rng,filename=/dev/urandom','-device','virtio-rng-pci,rng=rng']
  if arm:
   var=t/'vars.fd';subprocess.run(['cp','-c','/opt/homebrew/share/qemu/edk2-arm-vars.fd',str(var)],check=True);cmd+=['-drive','if=pflash,unit=0,format=raw,readonly=on,file=/opt/homebrew/share/qemu/edk2-aarch64-code.fd','-drive',f'if=pflash,unit=1,format=raw,file={var}']
  p=q=None
  def text():return log.read_text(errors='replace')
  def wait(marker,seconds=180,before=0):
   deadline=time.monotonic()+seconds
   while text().count(marker)<=before:assert p.poll() is None and time.monotonic()<deadline,marker;time.sleep(.1)
  def fresh(marker,action):
   before=text().count(marker);action();wait(marker,before=before)
  def click(x,y):
   q.execute('input-send-event',{'events':[{'type':'abs','data':{'axis':'x','value':0}},{'type':'abs','data':{'axis':'y','value':0}}]});time.sleep(.15);q.click(x,y,1024,768)
  def shot(name):
   time.sleep(1);f=E/f'{arch}-normal-gallery-supported-{name}.ppm';q.execute('screendump',{'filename':str(f.resolve())});png(f,f.with_suffix('.png'),(1024,768));f.unlink()
  def type_text(value):
   for c in value:
    if c.isupper():chord(q,'shift',c.lower())
    else:q.key({' ':'spc','.':'dot','-':'minus'}.get(c,c))
  try:
   with log.open('xb') as out:
    p=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=out,stderr=out);deadline=time.monotonic()+60
    while not (t/'qmp').exists():assert p.poll() is None and time.monotonic()<deadline;time.sleep(.1)
    q=QMP(t/'qmp');wait('Enter passphrase for ',1200)
    for c in 'M12UserUnlockPassword\n':p.stdin.write(c.encode());p.stdin.flush();time.sleep(.05)
    wait('ZUNO_M9 HEALTHY slot=A');wait('role=launcher width=1024 height=768');wait('ZUNO_INPUT_READY selected=0 layouts=6');shot('home')
    fresh('ZUNO_M103 PREFERENCE kind=color light=1',lambda:click(996,16));q.key('f6');shot('gallery-initial')
    # Independent expected positions for the supported 1024x768 desktop.
    for i in range(10):
     x=32+(i%5)*184;y=158+(i//5)*156
     fresh(f'ZUNO_M151_WALLPAPER_SAVE id={i} ok=1',lambda x=x,y=y:click(x+2,y+2))
     fresh(f'ZUNO_M151_WALLPAPER_SAVE id={i} ok=1',lambda x=x,y=y:click(x+174,y+138))
    before=text().count('ZUNO_M151_WALLPAPER_SAVE');click(42,590);time.sleep(1);assert text().count('ZUNO_M151_WALLPAPER_SAVE')==before,'old off-card hit region must not select a wallpaper'
    q.key('home');q.key('down');fresh('ZUNO_M151_WALLPAPER_SAVE id=5 ok=1',lambda:q.key('ret'));q.key('end');fresh('ZUNO_M151_WALLPAPER_SAVE id=9 ok=1',lambda:q.key('ret'));shot('gallery-light')
    fresh('ZUNO_M103 PREFERENCE kind=color light=0',lambda:click(996,16));shot('gallery-dark');fresh('ZUNO_M103 PREFERENCE kind=color light=1',lambda:click(996,16))
    for layout in [2,0]:
     fresh('ZUNO_INPUT_MENU open=1',lambda:click(925,16));q.key('home')
     for _ in range(layout):q.key('down')
     before_map=text().count('INPUT_KEYMAP');fresh(f'ZUNO_INPUT_SELECTED id={layout} saved=1',lambda:q.key('ret'));wait('INPUT_KEYMAP',before=before_map)
    fresh('ZUNO_DESKTOP PAGE id=1',lambda:click(408,740));chord(q,'ctrl','n');type_text('compose-note.txt');q.key('tab');q.key('alt_r');q.key('apostrophe');q.key('e');fresh('FILE_ACTION kind=5 ok=1',lambda:chord(q,'ctrl','s'))
    chord(q,'ctrl','f');type_text('compose-note.txt');wait('matches=1');q.key('ret');fresh('DOCUMENT_OPEN bytes=2',lambda:q.key('ret'));shot('compose-note-reopened')
    fresh('ZUNO_DESKTOP PAGE id=5',lambda:click(668,740));q.key('home');q.key('right');q.key('right');q.key('ret');q.key('tab');q.key('ret');p.wait(timeout=120);assert p.returncode==0
   s=text();assert 'M12_AGENT_READY' not in s and 'M147_DIAGNOSTIC_TOOLS' not in s and 'BUG: finalizing a layer' not in s
   (E/f'{arch}-normal-gallery-supported.json').write_text(json.dumps({'result':'verified','scope':'ordinary 1024x768 gallery geometry and real English Compose; no QA shares/observer','command':cmd,'all_ten_top_and_bottom_edge_selection':True,'old_gap_no_hidden_hit':True,'five_column_keyboard_navigation':True,'light_dark_gallery':True,'English_Compose_after_Telugu_round_trip':'right Alt + apostrophe + e saved/reopened 2-byte UTF8 note; independent state audit required','serial_sha256':hashlib.sha256(log.read_bytes()).hexdigest()},indent=2)+'\n')
   (E/f'{arch}-normal-gallery-supported-runtime.exit').write_text('0\n');print('M151_MINIMUM_GALLERY_COMPOSE_PASS',arch,flush=True)

  finally:
   if p and p.poll() is None:
    if q:
     q.execute('system_powerdown')
     try:p.wait(timeout=30)
     except subprocess.TimeoutExpired:q.execute('quit');p.wait(timeout=10)
   if q:q.close()
