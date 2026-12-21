"""Exercise removal, a separate reinstall boot, then a third ordinary cold start."""
import runpy,re,sys,time
from PIL import Image
from test_desktop import chord
from f15_common import (hd,bulk,logs,disks,scripts,need,ordered,read,save,last,pin,steps,choices,parent_sha,disk_check)
need(read(logs/'source.json')['disk']==parent_sha,'input proof')
desktop=runpy.run_path(str(scripts/'fresh-apps-ui.py'))
def icon(ui,tag,visible):
    time.sleep(.7)
    text=ui.snap(tag)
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
def remove(ui):
    review=lambda:ui.event('ZUNO_GUIDED REMOVE_REVIEW',lambda:ui.click(540,340))
    review()
    ui.snap('default')
    ui.click(310,235)
    time.sleep(.35)
    ui.snap('before-cancel')
    ui.event('ZUNO_M105 SNAPSHOT valid=1 status_request=1',lambda:ui.click(100,330),55)
    icon(ui,'cancelled',True)
    review()
    time.sleep(.35)
    ui.snap('reopened')
    if choice=='delete':ui.click(310,235)
    time.sleep(.35)
    ui.snap('selected')
    start=time.monotonic()
    ui.event('ZUNO_GUIDED REMOVED',lambda:ui.click(280,330),180)
    result['remove_s']=round(time.monotonic()-start,2)
    icon(ui,'removed',False)
    ui.event('ZUNO_DESKTOP PAGE id=1',lambda:ui.click(405,719))
    apps(ui)
    icon(ui,'refreshed',False)
    home(ui)
def flow(ui):
    q=ui.q
    args=ui.guest.process.args
    need('-virtfs' not in args and not any('zuno-fex-' in str(x) for x in args) and args[args.index('-accel')+1]=='hvf','profile')
    result.update(qemu=q.version,vcpus=len(q.execute('query-cpus-fast')),ram=q.execute('query-memory-size-summary')['base-memory'],unlocks=ui.guest.unlock_count)
    need((result['vcpus'],result['ram'],result['unlocks'])==(2,1024**3,1),'guest resources')
    apps(ui)
    icon(ui,'initial',stage!='reinstall')
    if stage=='remove':
        remove(ui)
        return
    if stage=='reinstall':
        begin=time.monotonic()
        ui.install('npp')
        result['install_s']=round(time.monotonic()-begin,2)
        icon(ui,'restored',True)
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
    if stage=='guard':
        ui.event('FOCUS_ENTER',lambda:chord(q,'alt','tab'),15)
        icon(ui,'switched',True)
        ui.event('ZUNO_GUIDED REMOVE_REVIEW',lambda:ui.click(540,340))
        ui.click(310,235)
        time.sleep(.6)
        ui.event('ZUNO_DESKTOP CONTROL_REPLY ok=0',lambda:ui.click(280,330),15)
        ui.snap('refusal')
        ui.event('ZUNO_M105 SNAPSHOT valid=1 status_request=1',lambda:ui.click(100,330),55)
        icon(ui,'retained',True)
        chord(q,'alt','tab')
        time.sleep(.7)
        ui.snap('returned')
    ui.click(350,190)
    time.sleep(.7)
    chord(q,'alt','f4')
    time.sleep(5)
    icon(ui,'closed',True)
    if stage=='cold':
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
        from f15_report import archive,locate,shot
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
def validate(trace):
    need('Failure to setup client' not in trace and 'ZUNO_WINDOWS INSTALLED' not in trace,'runtime conflict or unexpected ZIP install')
    need(re.findall('GRUB_SELECT slot=([AB])',trace)==['A'] and not re.search('HEALTH_FAILED|Kernel panic|Oops:|oom-kill:|EXT4-fs error|SQUASHFS error|debug-shell.service|ZUNO_FEX_IMPORTED',trace),'boot health')
    events=['GRUB_SELECT slot=A','ZUNO_FEX_READY sha256='+pin,'CONFIRM_MARKED slot=A','HEALTHY slot=A version=1.3.17','LOGIN_ACTIVE']
    if stage=='remove':
        events+=['ZUNO_GUIDED REMOVE_REVIEW','ZUNO_GUIDED REMOVE_REVIEW','ZUNO_F15 REMOVED remove-'+choice,'ZUNO_GUIDED REMOVED']
    else:
        if stage=='reinstall':
            events+=['ZUNO_GUIDED FILE_CLICK count=2','ZUNO_GUIDED REVIEW','ZUNO_GUIDED CONFIRMED','ZUNO_F15 INSTALLED','ZUNO_GUIDED INSTALLED']
        events+=['ZUNO_F14 EDITOR_ICON','ZUNO_F15 LAUNCH']
        if stage=='cold':events+=['ZUNO_GUIDED ICON','ZUNO_WINDOWS LAUNCH']
    if stage=='guard':
        events+=['ZUNO_GUIDED REMOVE_REVIEW','ZUNO_DESKTOP CONTROL_REPLY ok=0']
        need('ZUNO_GUIDED REMOVED' not in trace,'live editor removed')
    ordered(trace,events+['reboot: Power down'])
    for marker,active in [('ZUNO_F15 REMOVED',stage=='remove'),('ZUNO_F15 INSTALLED',stage=='reinstall'),('ZUNO_F15 LAUNCH',stage!='remove'),('ZUNO_WINDOWS LAUNCH',stage=='cold'),('ZUNO_WINDOWS REMOVED',False)]:
        need(trace.count(marker)==int(active),marker)
for label in sys.argv[1:]:
    choice,stage,attempt=label.split('-')
    need(((choice in choices and stage in steps) or (choice,stage)==('live','guard')) and attempt.isdigit(),'label')
    parent=last(choice,{'guard':'start','remove':'start','reinstall':'remove','cold':'reinstall'}[stage])
    out=logs/label
    result=dict(choice=choice,stage=stage,parent=str(parent))
    print('Starting',label,flush=True)
    desktop['exercise']('arm64','desktop',label,str(parent.with_suffix('')),'reboot',location=(bulk,hd),workflow=flow,
                        expected_slot='A',expected_version='1.3.17',memory_mib=1024)
    validate((out/'boot.log').read_text(errors='replace'))
    result['disk']=disk_check(disks/(label+'.qcow2'),parent)
    save(out/'result.json',result)
    print('PASS',label,result,flush=True)
