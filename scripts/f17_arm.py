"""Reopen the signed F16 ARM64 desktop and its existing app data."""
from f16_common import *
from f15_report import archive,locate,shot,ref
from test_desktop import chord
from PIL import Image
desktop=runpy.run_path(str(scripts/'fresh-apps-ui.py'))
# Allow the current command to finish on a slow disk. Never resend input.
class TestQMP(desktop['QMP']):
    def receive(self):
        for attempt in range(5):
            try:return super().receive()
            except TimeoutError:
                if attempt==4:raise
desktop['exercise'].__globals__['QMP']=TestQMP
import f17_common as f17
bulk,hd=f17.bulk,f17.hd
disks,logs=bulk/'arm64',hd/'arm64'
for folder in (disks,logs):
    need(not folder.is_symlink(),'path')
    folder.mkdir(exist_ok=True)
label=sys.argv[1]
need(re.fullmatch('reopen-[0-9]+',label),'label')
parent=bulk.parent/'ZunoOS-f16-r1/signed/arm64/normal-1.qcow2'
frozen(parent,'07d7858ae3e44f7f00bb25d190329069a7c80c8a8c4621018a9cbbb6eee6a5d0')
out,disk=logs/label,disks/(label+'.qcow2')
slot,version='B','1.3.18'
result=dict(parent=str(parent),version=version,slot=slot)
# F16 desktop probes retained for exact saved text, archive and member matching.
def icon(ui,tag,visible):
    for i in range(20):
        time.sleep(.7)
        probe='waiting-'+tag+'-'+str(i)
        ui.snap(probe)
        im=shot(out,probe)
        if all(max(abs(x-y) for x,y in zip(im.getpixel(pt),want))<=2 for pt,want in [((198,207),(36,84,148)),((198,333),(26,125,74))]):
            break
    # Retain the exact ready frame, not a second asynchronous capture.
    import shutil
    for ext in ('.png','.txt'):shutil.copyfile(out/(probe+ext),out/(tag+ext))
    with Image.open(out/(tag+'.png')) as im:
        im=im.convert('RGB')
        def count(box,color):
            return sum(n for n,c in im.crop(box).getcolors(2000) if max(abs(a-b) for a,b in zip(c,color))<=2)
        z=count((193,195,227,227),(36,84,148))
        n=count((193,325,223,357),(26,125,74))
    result[tag]=dict(editor=n,zip=z)
    need(z>250,'7-Zip missing '+tag)
    need(n>250 if visible else n==0,'editor icon '+tag+' '+str(n))
def home(ui):
    ui.event('ZUNO_DESKTOP PAGE id=0',lambda:ui.click(353,719))
def apps(ui):
    ui.event('ZUNO_DESKTOP PAGE id=4',lambda:ui.click(613,719))
def flow(ui):
    q=ui.q
    args=ui.guest.process.args
    result.update(qemu=q.version,vcpus=len(q.execute('query-cpus-fast')),ram=q.execute('query-memory-size-summary')['base-memory'],unlocks=ui.guest.unlock_count)
    need((result['vcpus'],result['ram'],result['unlocks'])==(2,1024**3,1),'guest resources')
    apps(ui)
    icon(ui,'initial',True)
    begin=time.monotonic()
    ui.event('ZUNO_F14 EDITOR_ICON',lambda:ui.click(248,340),12)
    ui.guest.wait('ZUNO_F15 LAUNCH',timeout=30)
    for i in range(45):
        tag='editor'+str(i)
        text=ui.snap(tag)
        if 'Search' in text and ('Encoding' in text or 'Language' in text):break
        time.sleep(.6)
    else:raise RuntimeError('editor toolbar')
    result.update(window=tag,launch_s=round(time.monotonic()-begin,2))
    time.sleep(1.0)
    ui.snap('opened')
    need(locate(shot(out,'opened'),ref),'saved Notepad++ text')
    ui.click(350,190)
    time.sleep(.7)
    chord(q,'alt','f4')
    time.sleep(5)
    icon(ui,'closed',True)
    ui.launch()
    for i in range(35):
        text=ui.snap('archive'+str(i))
        if 'Test' in text and 'Extract' in text:break
        time.sleep(.6)
    else:raise RuntimeError('archive toolbar')
    time.sleep(.9)
    q.key('z')
    time.sleep(.6)
    q.key('ret')
    for attempt in range(20):
        time.sleep(.75)
        tag='member'+str(attempt)
        ui.snap(tag)
        if all(locate(shot(out,tag),archive.crop(b)) for b in ((129,262,187,274),(130,123,230,139))):
            ui.snap('inside')
            break
    else:raise RuntimeError('7-Zip archive view never ready')
    chord(q,'alt','f4')
    time.sleep(4)
    home(ui)
    need('-virtfs' not in args and args[args.index('-accel')+1]=='hvf','profile')
desktop['exercise']('arm64','desktop',label,str(parent.with_suffix('')),'reboot',location=(bulk,hd),workflow=flow,control_root=bulk,screenshot_dir=out,expected_slot=slot,expected_version=version,memory_mib=1024)
def verify():
    trace=(out/'boot.log').read_text(errors='replace')
    markers=['GRUB_SELECT slot=B','ZUNO_FEX_READY sha256='+pin,'CONFIRM_MARKED slot=B','HEALTHY slot=B version=1.3.18','LOGIN_ACTIVE']
    need(re.findall('GRUB_SELECT slot=([AB])',trace)==['B'],'boot order')
    markers+=['ZUNO_F14 EDITOR_ICON','notepad++.exe: OK','ZUNO_F15 LAUNCH','ZUNO_GUIDED ICON','ZUNO_WINDOWS LAUNCH']
    need(all(locate(shot(out,'inside'),archive.crop(b)) for b in ((129,262,187,274),(130,123,230,139))),'ZIP and member')
    need(trace.count('ZUNO_F15 LAUNCH')==trace.count('ZUNO_WINDOWS LAUNCH')==1,'single launches')
    ordered(trace,markers+['reboot: Power down'])
    need(not re.search(r'Kernel panic|Oops:|oom-kill:|Out of memory:|EXT4-fs error|SQUASHFS error|ZUNO_FEX_IMPORTED|ZUNO_GUIDED CONFIRMED|ZUNO_(WINDOWS|F15) (INSTALLED|REMOVED)|Failure to setup client|ZUNO_RC=[1-9]',trace),'boot health')
    result['disk']=disk_check(disk,parent)
    save(out/'result.json',result)
    print('PASS',label,slot,version,result['disk'],flush=True)
verify()
