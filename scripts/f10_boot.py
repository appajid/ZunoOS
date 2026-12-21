"""Retry in the ordinary desktop, then verify two unaided boots of the signed A root."""
import sys,time,re,runpy
from PIL import Image
from test_desktop import chord
from f10_common import (scripts,hd,bulk,media,logs,disks,need,ordered,recovered,proof,prior,expected,
                       save,read,sha,frozen,disk_check)
desktop=runpy.run_path(str(scripts/'fresh-apps-ui.py'))
picker=runpy.run_path(str(scripts/'check-signed-1313-backups.py'))
exercise=desktop['exercise']
def guest(*args,**kw):
    g=desktop['Guest'](*args,**kw)
    argv=g.process.args
    need(argv[argv.index('-accel')+1]=='hvf' and not any('zuno-fex-' in str(x) or 'savevm' in str(x) for x in argv),'ARM64 profile')
    need(argv.count('-virtfs')==int(updating),'only update media attached')
    if updating:
        share=argv[argv.index('-virtfs')+1]
        need('readonly=on' in share and 'path='+str(media)+',' in share,'read-only update share')
    return g
def flow(ui):
    q=ui.q
    result.update(qemu=q.version,vcpus=len(q.execute('query-cpus-fast')),ram=q.execute('query-memory-size-summary')['base-memory'],unlocks=ui.guest.unlock_count)
    need(result['vcpus']==2 and result['ram']==1024**3 and result['unlocks']==1,'guest profile')
    if updating:
        picker['identity'](ui,'1.3.16','B')
        picker['install_from_picker'](ui,proof)
        return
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
def check_window(out,result):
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
def audit():
    trace=(out/'boot.log').read_text(errors='replace')
    need(re.findall(r'GRUB_SELECT slot=([AB])',trace)==[slot],'unexpected boot order')
    need(not re.search('HEALTH_FAILED|reboot: Restarting system|Kernel panic|Oops:|oom-kill:|EXT4-fs error|SQUASHFS error|ZUNO_FEX_IMPORTED|ZUNO_GUIDED CONFIRMED|ZUNO_WINDOWS INSTALLED|debug-shell.service',trace),'unexpected boot or app operation')
    markers=['GRUB_SELECT slot='+slot,'ZUNO_FEX_READY sha256='+expected['pack'],'CONFIRM_MARKED slot='+slot,
             f'HEALTHY slot={slot} version={version}','LOGIN_ACTIVE']
    if updating:
        markers+=['ZUNO_UPDATE_UI FILES count=1','ZUNO_UPDATE_UI SUBMITTED','INSTALL_WORKER_BEGIN active=B',
            'ZUNO_TRUST VERIFIED manifest_sha256='+proof['manifest_sha256']+' payload_verity=1',
            'INSTALL_WORKER_COMPLETE verified_exit=0','STAGE_COMPLETE inactive_ready=1 reboot_required=1','ZUNO_UPDATE_UI READY']
    else:
        markers+=['ZUNO_GUIDED ICON','ZUNO_WINDOWS LAUNCH']
        need('INSTALL_WORKER_BEGIN' not in trace,'unexpected staging')
        check_window(out,result)
    ordered(trace,markers+['reboot: Power down'])
    result['disk']=disk_check(disks/(phase+'.qcow2'),parent,updating)
    save(out/'result.json',result)
    print('PASS',result,flush=True)
exercise.__globals__['Guest']=guest
for phase in sys.argv[1:]:
    need(phase in ('retry','updated','cold','repeat'),'unknown phase')
    updating=phase=='retry'
    slot,version=('B','1.3.16') if updating else ('A','1.3.17')
    result=dict(phase=phase,slot=slot,version=version)
    out=logs/phase
    if updating:
        parent=recovered
        frozen(parent,read(logs/'source.json')['disk'])
        frozen(media/'managed-alpha.raucb',proof['bundle_sha256'])
    else:
        prev={'updated':'retry','cold':'updated','repeat':'cold'}[phase]
        parent=disks/(prev+'.qcow2')
        frozen(parent,read(logs/prev/'result.json')['disk'])
    print('Booting',phase,slot,version,flush=True)
    exercise('arm64','desktop',phase,str(parent.with_suffix('')),'reboot',location=(bulk,hd),expected_slot=slot,expected_version=version,
             memory_mib=1024,workflow=flow,update_folder=media if updating else None)
    audit()
