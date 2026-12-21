"""Use ordinary Settings and Apps UI. No debug console or shared directory."""
import re,runpy,sys,time
from PIL import Image
from test_desktop import chord
from f11_common import (hd,bulk,logs,disks,scripts,phases,inputs,pack,damaged,start,parent_sha,
                        need,read,save,pin,ordered,disk_check,frozen)
desktop=runpy.run_path(str(scripts/'fresh-apps-ui.py'))
exercise=desktop['exercise']
def guest(arch,disk,log,tmp,args,**kw):
    media={'install':pack,'damaged':damaged}.get(phase)
    if media:
        args+=['-drive',f'file={media},format=raw,if=none,id=runtime,readonly=on',
               '-device','virtio-blk-pci,drive=runtime,serial=zuno-fex-runtime']
    g=desktop['Guest'](arch,disk,log,tmp,args,**kw)
    argv=g.process.args
    need('-virtfs' not in argv and argv[argv.index('-accel')+1]=='hvf','guest profile')
    result['media']=[x for x in argv if 'serial=zuno-fex-' in str(x)]
    need(len(result['media'])==int(bool(media)),'media count')
    return g
exercise.__globals__['Guest']=guest
def apps(ui,label,visible):
    ui.event('ZUNO_DESKTOP PAGE id=4',lambda:ui.click(613,719))
    time.sleep(.7)
    text=ui.snap(label)
    with Image.open(out/(label+'.png')) as im:
        colors=im.convert('RGB').crop((193,195,227,227)).getcolors(2000)
    count=sum(n for n,c in colors if max(abs(a-b) for a,b in zip(c,(36,84,148)))<=2)
    need(count>250 if visible else count==0,'icon '+str(count))
    result[label+'_pixels']=count
    if not visible:need('unavailable' in text.lower(),'unavailable label')
def home(ui):
    ui.event('ZUNO_DESKTOP PAGE id=0',lambda:ui.click(353,719))
def workflow(ui):
    q=ui.q
    result.update(qemu=q.version,vcpus=len(q.execute('query-cpus-fast')),ram=q.execute('query-memory-size-summary')['base-memory'],unlocks=ui.guest.unlock_count)
    need((result['vcpus'],result['ram'],result['unlocks'])==(2,1024**3,1),'profile')
    apps(ui,'initial',phase in ('remove','restored'))
    if phase=='restored':
        launch(ui)
        return
    home(ui)
    ui.event('role=settings width=800 height=680 maximized=0 activated=1',lambda:chord(q,'ctrl','2'),25)
    need('Windows' in ui.snap('settings'),'Windows entry')
    if phase=='install':
        ui.event('maximized=1',lambda:q.key('f10'),12)
        ui.snap('maximized')
        action=lambda:ui.click(654,355)
    else:action=lambda:q.key('w')
    ui.event('ZUNO_F7_PANEL '+('active' if phase=='remove' else 'absent'),action,20)
    ui.snap('panel')
    primary=lambda:ui.click(343,377)
    ui.event('ZUNO_F7_REVIEW',primary,10)
    ui.snap('review')
    ui.event('ZUNO_F7_CANCEL',lambda:q.key('esc'),10)
    ui.snap('cancel')
    ui.event('ZUNO_F7_REVIEW',primary,10)
    begin=time.monotonic()
    state={'remove':'removed','install':'staged'}.get(phase,'unavailable')
    ui.event('ZUNO_F7_PANEL '+state,primary,60)
    result.update(state=state,seconds=round(time.monotonic()-begin,2))
    text=ui.snap('result')
    need({'removed':'Removal scheduled','unavailable':'Could not complete','staged':'Installation complete'}[state] in text,'result text')
    ui.event('ZUNO_DESKTOP PAGE id=0',lambda:ui.click(130,377),12)
    apps(ui,'after',False)
    home(ui)
def launch(ui):
    begin=time.monotonic()
    ui.launch()
    for i in range(16):
        text=ui.snap('opened'+str(i))
        if 'Extract' in text and 'Test' in text:break
        time.sleep(.5)
    else:raise RuntimeError('7-Zip toolbar')
    result['launch_check_s']=round(time.monotonic()-begin,2)
    ui.q.key('z')
    time.sleep(.6)
    ui.q.key('ret')
    time.sleep(1)
    ui.snap('inside')
    chord(ui.q,'alt','f4')
    time.sleep(5)
    home(ui)
def verify():
    trace=(out/'boot.log').read_text(errors='replace')
    need(re.findall(r'GRUB_SELECT slot=([AB])',trace)==['A'],'boot')
    need(not re.search('HEALTH_FAILED|Kernel panic|Oops:|oom-kill:|EXT4-fs error|SQUASHFS error|ZUNO_GUIDED CONFIRMED|ZUNO_WINDOWS INSTALLED|debug-shell.service',trace),'guest health')
    events=['GRUB_SELECT slot=A','ZUNO_FEX_READY sha256='+pin if phase in ('remove','restored') else 'ZUNO_FEX_ABSENT',
            'CONFIRM_MARKED slot=A','HEALTHY slot=A version=1.3.17','LOGIN_ACTIVE']
    if phase=='restored':
        events+=['ZUNO_GUIDED ICON','ZUNO_WINDOWS LAUNCH']
    else:
        events+=['ZUNO_F7_REVIEW','ZUNO_F7_CANCEL','ZUNO_F7_REVIEW']
        events+=dict(remove=['ZUNO_F7_REMOVE_DONE'],missing=['ZUNO_F7_MEDIA_REQUIRED'],damaged=['ZUNO_FEX_IMPORT_REFUSED'],
                     install=['ZUNO_FEX_IMPORTED','ZUNO_F7_INSTALL_DONE'])[phase]
        events+=['ZUNO_F7_PANEL '+result['state']]
    ordered(trace,events+['reboot: Power down'])
    for marker,stage in [('ZUNO_FEX_IMPORTED','install'),('ZUNO_F7_REMOVE_DONE','remove'),('ZUNO_WINDOWS LAUNCH','restored')]:
        need(trace.count(marker)==int(phase==stage),marker)
    result['disk']=disk_check(disks/(label+'.qcow2'),parent)
    save(out/'result.json',result)
    print('PASS',result,flush=True)
if __name__=='__main__':
    data=inputs()
    if not hd.exists():
        disks.mkdir(parents=True)
        logs.mkdir(parents=True)
        save(logs/'source.json',data)
    need(read(logs/'source.json')==data,'inputs')
    for label in sys.argv[1:]:
        phase=label.split('-')[0]
        i=phases.index(phase)
        need(re.fullmatch('[a-z]+-[0-9]+',label),'label')
        if i:
            last,=(p for p in logs.glob(phases[i-1]+'-*/result.json'))
            parent=disks/(last.parent.name+'.qcow2')
            frozen(parent,read(last)['disk'])
        else:parent=start
        result=dict(phase=phase,parent=parent.name)
        out=logs/label
        print('Starting',label,flush=True)
        exercise('arm64','desktop',label,str(parent.with_suffix('')),'reboot',location=(bulk,hd),workflow=workflow,
                 expected_slot='A',expected_version='1.3.17',memory_mib=1024)
        verify()
