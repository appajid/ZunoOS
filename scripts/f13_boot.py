"""Exercise removal, a separate reinstall boot, then a third ordinary cold start."""
import runpy,re,sys,time
from PIL import Image
from test_desktop import chord
from f13_common import (hd,bulk,logs,disks,scripts,need,ordered,read,save,last,pin,steps,choices,start_pin,disk_check)
need(read(logs/'source.json')['disk']==start_pin,'input proof')
desktop=runpy.run_path(str(scripts/'fresh-apps-ui.py'))
def icon(ui,tag,visible):
    time.sleep(.7)
    text=ui.snap(tag)
    with Image.open(out/(tag+'.png')) as im:
        colors=im.convert('RGB').crop((193,195,227,227)).getcolors(2000)
    n=sum(n for n,c in colors if max(abs(a-b) for a,b in zip(c,(36,84,148)))<=2)
    result[tag]=n
    need(n>250 if visible else n==0,'icon '+tag+' '+str(n))
    need(('Remove 7-Zip' in text) if visible else ('Open Files' in text and 'Remove 7-Zip' not in text),'launcher '+tag)
def home(ui):
    ui.event('ZUNO_DESKTOP PAGE id=0',lambda:ui.click(353,719))
def apps(ui):
    ui.event('ZUNO_DESKTOP PAGE id=4',lambda:ui.click(613,719))
def remove(ui):
    review=lambda:ui.event('ZUNO_GUIDED REMOVE_REVIEW',lambda:ui.click(540,210))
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
        ui.install()
        result['install_s']=round(time.monotonic()-begin,2)
        icon(ui,'restored',True)
    begin=time.monotonic()
    ui.launch()
    for i in range(24):
        tag='opened'+str(i)
        t=ui.snap(tag)
        if 'Extract' in t and 'Test' in t:break
        time.sleep(.5)
    else:raise RuntimeError('toolbar')
    result.update(window=tag,launch_s=round(time.monotonic()-begin,2))
    time.sleep(.8)
    ui.snap('workspace')
    if choice=='keep':
        q.key('z')
        time.sleep(.65)
        q.key('ret')
        time.sleep(1)
        ui.snap('inside')
    chord(q,'alt','f4')
    time.sleep(5)
    home(ui)
def validate(trace):
    need(re.findall('GRUB_SELECT slot=([AB])',trace)==['A'] and not re.search('HEALTH_FAILED|Kernel panic|Oops:|oom-kill:|EXT4-fs error|SQUASHFS error|debug-shell.service|ZUNO_FEX_IMPORTED',trace),'boot health')
    events=['GRUB_SELECT slot=A','ZUNO_FEX_READY sha256='+pin,'CONFIRM_MARKED slot=A','HEALTHY slot=A version=1.3.17','LOGIN_ACTIVE']
    if stage=='remove':
        events+=['ZUNO_GUIDED REMOVE_REVIEW','ZUNO_GUIDED REMOVE_REVIEW','ZUNO_WINDOWS REMOVED remove-'+choice,'ZUNO_GUIDED REMOVED']
    else:
        if stage=='reinstall':
            events+=['ZUNO_GUIDED FILE_CLICK count=2','ZUNO_GUIDED REVIEW','ZUNO_GUIDED CONFIRMED','ZUNO_WINDOWS INSTALLED','ZUNO_GUIDED INSTALLED']
        events+=['ZUNO_GUIDED ICON','ZUNO_WINDOWS LAUNCH']
    ordered(trace,events+['reboot: Power down'])
    for marker,active in [('ZUNO_WINDOWS REMOVED',stage=='remove'),('ZUNO_WINDOWS INSTALLED',stage=='reinstall'),('ZUNO_WINDOWS LAUNCH',stage!='remove')]:
        need(trace.count(marker)==int(active),marker)
for label in sys.argv[1:]:
    choice,stage,attempt=label.split('-')
    need(choice in choices and stage in steps and attempt.isdigit(),'label')
    parent=last(choice,{'remove':'start','reinstall':'remove','cold':'reinstall'}[stage])
    out=logs/label
    result=dict(choice=choice,stage=stage,parent=str(parent))
    print('Starting',label,flush=True)
    desktop['exercise']('arm64','desktop',label,str(parent.with_suffix('')),'reboot',location=(bulk,hd),workflow=flow,
                        expected_slot='A',expected_version='1.3.17',memory_mib=1024)
    validate((out/'boot.log').read_text(errors='replace'))
    result['disk']=disk_check(disks/(label+'.qcow2'),parent)
    save(out/'result.json',result)
    print('PASS',label,result,flush=True)
