"""Observe an automatic fallback or the subsequent cold boot. No debug shell or guest shares."""
import runpy,sys,time,json,re,subprocess
from pathlib import Path
from PIL import Image
from test_desktop import chord
scripts=Path(__file__).resolve().parent
common=runpy.run_path(str(scripts/'f9-arm.py'))
bulk,hd,prior,disks,logs,need,read,save,ordered,frozen,disk_check=(common[n] for n in
    ('bulk','hd','prior','disks','logs','need','read','save','ordered','frozen','disk_check'))
desktop=runpy.run_path(str(scripts/'fresh-apps-ui.py'))
exercise=desktop['exercise']
phase=sys.argv[1]
need(phase in ('fallback','cold'),'stage')
first=phase=='fallback'
parent='trial' if first else 'clean'
src=read(logs/('source.json' if first else 'clean.json'))
frozen(disks/(parent+'.qcow2'),src[parent])
result=dict(phase=phase)
out=logs/phase
def guest(*args,**kw):
    guest=desktop['Guest'](*args,**kw)
    argv=guest.process.args
    result['accel']=argv[argv.index('-accel')+1]
    need(result['accel']=='hvf' and '-virtfs' not in argv and not any('zuno-fex-' in str(x) or 'savevm' in str(x) for x in argv),'devices')
    return guest

def flow(ui):
    q=ui.q
    result.update(qemu=q.version,vcpus=len(q.execute('query-cpus-fast')),ram=q.execute('query-memory-size-summary')['base-memory'],unlocks=ui.guest.unlock_count)
    need(result['vcpus']==2 and result['ram']==1024**3,'profile')
    ui.event('ZUNO_DESKTOP PAGE id=4',lambda:ui.click(613,719))
    time.sleep(.7)
    ui.snap('launcher')
    start=time.monotonic()
    ui.launch()
    for i in range(15):
        text=ui.snap('opened'+str(i))
        if 'Extract' in text and 'Test' in text:break
        time.sleep(.5)
    else:raise RuntimeError('7-Zip toolbar')
    result.update(launch_check_s=round(time.monotonic()-start,2),window='opened'+str(i))
    q.key('z')
    time.sleep(.6)
    q.key('ret')
    time.sleep(1)
    ui.snap('inside')
    chord(q,'alt','f4')
    time.sleep(5)
    ui.event('ZUNO_DESKTOP PAGE id=0',lambda:ui.click(353,719))
def match(im,template):
    # Find an identical glyph row at any placement, then compare the full text.
    w,h=template.size
    needle=template.tobytes()
    buf=im.tobytes()
    pos=-1
    while True:
        pos=buf.find(needle[7*w*3:8*w*3],pos+1)
        if pos<0: return False
        y,x=divmod(pos//3,im.width)
        if pos%3==0 and im.crop((x,y-7,x+w,y-7+h)).tobytes()==needle: return True
def audit():
    trace=(out/'boot.log').read_text(errors='replace')
    result['order']=re.findall('GRUB_SELECT slot=([AB])',trace)
    need(result['order']==(['A','B'] if first else ['B']),'boot selection')
    restart='reboot: Restarting system'
    failure='HEALTH_FAILED slot=A version=1.3.17 reboot_for_bootloader_fallback=1'
    need(trace.count('HEALTH_FAILED')==trace.count(restart)==int(first),'exact failed boot count')
    markers=['GRUB_SELECT slot=A',failure,restart] if first else []
    ordered(trace,markers+['GRUB_SELECT slot=B','ZUNO_FEX_READY sha256='+read(prior/'signed-1/arm64/baseline/result.json')['pack'],
        'CONFIRM_MARKED slot=B','HEALTHY slot=B version=1.3.16','LOGIN_ACTIVE','ZUNO_GUIDED ICON','ZUNO_WINDOWS LAUNCH','reboot: Power down'])
    need(not re.search(r'HEALTHY slot=A|CONFIRM_MARKED slot=A|Kernel panic|Oops:|oom-kill:|EXT4-fs error|SQUASHFS error|ZUNO_FEX_IMPORTED|ZUNO_GUIDED CONFIRMED|ZUNO_WINDOWS INSTALLED|INSTALL_WORKER_BEGIN|debug-shell.service',trace),'unexpected action')
    with Image.open(out/'launcher.png') as im:
        colors=im.convert('RGB').crop((193,195,227,227)).getcolors(2000)
        result['icon']=sum(n for n,rgb in colors if max(abs(x-y) for x,y in zip(rgb,(36,84,148)))<=2)
        need(result['icon']>250,'launcher icon')
    # Match the name and path glyphs against the original F8 baseline in the same lineage.
    # Locate the canonical crops using the F6 reference so window position can vary.
    with Image.open(hd.parent/'f6-r1/arm64/install-1/inside.png') as ref,Image.open(out/'inside.png') as img,Image.open(prior/'signed-1/arm64/baseline/inside.png') as baseline:
        for box in ((129,262,187,274),(130,123,230,139)):
            for shot in (baseline,img):
                need(match(shot.convert('RGB'),ref.convert('RGB').crop(box)),'ZIP address and filename')
    result['disk']=disk_check(disks/(phase+'.qcow2'),disks/(parent+'.qcow2'))
    save(out/'result.json',result)
    print('PASS',result)
if __name__=='__main__':
    exercise.__globals__['Guest']=guest
    exercise('arm64','desktop',phase,parent,'reboot',location=(bulk,hd),expected_slot='B',expected_version='1.3.16',
             failed_trial='1.3.17' if first else None,memory_mib=1024,workflow=flow)
    audit()
