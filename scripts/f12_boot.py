"""Run Settings, double click the installer and exercise the existing launcher on ordinary boots."""
import runpy,re,sys,time
from PIL import Image
from test_desktop import chord
from f12_common import (hd,bulk,logs,disks,scripts,need,ordered,save,last,pack,pin,frozen,disk_check)
desktop=runpy.run_path(str(scripts/'fresh-apps-ui.py'))
exercise=desktop['exercise']
def guest(arch,disk,log,tmp,args,**kw):
    if phase=='runtime':
        frozen(pack,pin)
        args+=['-drive',f'file={pack},format=raw,if=none,id=runtime,readonly=on',
               '-device','virtio-blk-pci,drive=runtime,serial=zuno-fex-runtime']
    g=desktop['Guest'](arch,disk,log,tmp,args,**kw)
    argv=g.process.args
    need('-virtfs' not in argv and argv[argv.index('-accel')+1]=='hvf','VM profile')
    result['media']=[x for x in argv if 'serial=zuno-fex-' in str(x)]
    need(len(result['media'])==int(phase=='runtime'),'media')
    return g
exercise.__globals__['Guest']=guest
def icon(ui,name,present):
    time.sleep(.7)
    text=ui.snap(name)
    with Image.open(out/(name+'.png')) as im:
        colors=im.convert('RGB').crop((193,195,227,227)).getcolors(2000)
    n=sum(n for n,c in colors if max(abs(a-b) for a,b in zip(c,(36,84,148)))<=2)
    need(n>250 if present else n==0,'icon '+str(n))
    result[name+'_pixels']=n
    return text
def home(ui):
    ui.event('ZUNO_DESKTOP PAGE id=0',lambda:ui.click(353,719))
def workflow(ui):
    q=ui.q
    result.update(qemu=q.version,vcpus=len(q.execute('query-cpus-fast')),ram=q.execute('query-memory-size-summary')['base-memory'],unlocks=ui.guest.unlock_count)
    need((result['vcpus'],result['ram'],result['unlocks'])==(2,1024**3,1),'profile')
    ui.event('ZUNO_DESKTOP PAGE id=4',lambda:ui.click(613,719))
    before=icon(ui,'initial',phase=='cold')
    if phase=='runtime':
        need('unavailable' in before.lower(),'unexpected support')
        home(ui)
        ui.event('role=settings width=800 height=680 maximized=0 activated=1',lambda:chord(q,'ctrl','2'),25)
        need('Windows' in ui.snap('settings'),'Windows entry')
        ui.event('ZUNO_F7_PANEL absent',lambda:q.key('w'),20)
        ui.snap('panel')
        primary=lambda:ui.click(343,377)
        ui.event('ZUNO_F7_REVIEW',primary,10)
        ui.snap('review')
        start=time.monotonic()
        ui.event('ZUNO_F7_PANEL staged',primary,90)
        result['runtime_s']=round(time.monotonic()-start,2)
        need('Installation complete' in ui.snap('result'),'install confirmation')
        ui.event('ZUNO_DESKTOP PAGE id=0',lambda:ui.click(130,377),12)
        return
    if phase=='guided':
        need('Open Files' in before,'installer entry')
        start=time.monotonic()
        ui.install()
        result['guided_s']=round(time.monotonic()-start,2)
        icon(ui,'launcher',True)
    start=time.monotonic()
    ui.launch()
    for i in range(24):
        text=ui.snap('opened'+str(i))
        if 'Extract' in text and 'Test' in text:break
        time.sleep(.5)
    else:raise RuntimeError('missing toolbar')
    result.update(window='opened'+str(i),launch_check_s=round(time.monotonic()-start,2))
    if phase=='cold':
        q.key('z')
        time.sleep(.6)
        q.key('ret')
        time.sleep(1)
        ui.snap('inside')
    chord(q,'alt','f4')
    time.sleep(5)
    home(ui)
for label in sys.argv[1:]:
    need(re.fullmatch(r'(runtime|guided|cold)-[0-9]+',label),'label')
    phase=label.split('-')[0]
    parent,_=last(dict(runtime='prepare',guided='runtime',cold='create')[phase])
    out=logs/label
    result=dict(phase=phase,parent=parent.name)
    print('Starting',label,flush=True)
    exercise('arm64','desktop',label,str(parent.with_suffix('')),'reboot',location=(bulk,hd),workflow=workflow,
             expected_slot='A',expected_version='1.3.17',memory_mib=1024)
    trace=(out/'boot.log').read_text(errors='replace')
    need(re.findall('GRUB_SELECT slot=([AB])',trace)==['A'] and not re.search('HEALTH_FAILED|Kernel panic|Oops:|oom-kill:|EXT4-fs error|SQUASHFS error|debug-shell.service',trace),'ordinary A boot')
    events=['GRUB_SELECT slot=A','ZUNO_FEX_ABSENT' if phase=='runtime' else 'ZUNO_FEX_READY sha256='+pin,
            'CONFIRM_MARKED slot=A','HEALTHY slot=A version=1.3.17','LOGIN_ACTIVE']
    if phase=='runtime':events+=['ZUNO_F7_PANEL absent','ZUNO_F7_REVIEW','ZUNO_FEX_IMPORTED','ZUNO_F7_INSTALL_DONE','ZUNO_F7_PANEL staged']
    else:
        if phase=='guided':events+=['ZUNO_GUIDED FILE_CLICK count=2','ZUNO_GUIDED REVIEW','ZUNO_GUIDED CONFIRMED','ZUNO_WINDOWS INSTALLED','ZUNO_GUIDED INSTALLED']
        events+=['ZUNO_GUIDED ICON','ZUNO_WINDOWS LAUNCH']
    ordered(trace,events+['reboot: Power down'])
    need(trace.count('ZUNO_FEX_IMPORTED')==int(phase=='runtime') and trace.count('ZUNO_WINDOWS INSTALLED')==int(phase=='guided'),'reinstall')
    result['disk']=disk_check(disks/(label+'.qcow2'),parent)
    save(out/'result.json',result)
    print('PASS',result)
