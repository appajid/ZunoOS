"""Select the preview via RAUC or use the signed desktop picker. Replay on separate child disks."""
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
pressure=runpy.run_path(str(scripts/'check-1312-r2-pressure.py'))
picker=runpy.run_path(str(scripts/'check-signed-1313-backups.py'))
mode=sys.argv[1]
disks,logs=paths(mode)
def select(g,other):
    g.offset=g.log.stat().st_size
    end=f'F16_COMPLETE_{time.monotonic_ns()}'
    g.send(f'(set -e; rauc status mark-active other; systemctl stop rauc.service; sync; grub-editenv /boot-state/grub/grubenv list | grep -Fx "ORDER={other} {slot}"; echo F16_SELECTED_{other}); echo ZUNO_RC=$?; echo {end}')
    data=g.wait(end,timeout=90).decode(errors='replace')
    need('ZUNO_RC=0' in data and f'F16_SELECTED_{other}' in data,'RAUC selection')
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
    need(('-virtfs' in args)==picker_install and not any('zuno-fex-' in str(x) for x in args) and args[args.index('-accel')+1]=='hvf','profile')
    result.update(qemu=q.version,vcpus=len(q.execute('query-cpus-fast')),ram=q.execute('query-memory-size-summary')['base-memory'],unlocks=ui.guest.unlock_count)
    need((result['vcpus'],result['ram'],result['unlocks'])==(2,1024**3,2 if failure else 1),'guest resources')
    if picker_install:
        picker['identity'](ui,'1.3.17','A')
        picker['install_from_picker'](ui,proof)
        return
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
    if qa:select(ui.guest,'B' if slot=='A' else 'A')
def verify():
    trace=(out/'boot.log').read_text(errors='replace')
    need(re.findall('GRUB_SELECT slot=([AB])',trace)==(['B','A'] if failure else [slot]),'boot order')
    need(trace.count('HEALTH_FAILED')==trace.count('reboot: Restarting system')==int(failure),'reboot count')
    markers=['GRUB_SELECT slot=B','HEALTH_FAILED slot=B version=1.3.18 reboot_for_bootloader_fallback=1','reboot: Restarting system'] if failure else []
    need(not failure or ('CONFIRM_MARKED slot=B' not in trace and 'HEALTHY slot=B' not in trace),'bad trial confirmed')
    markers += ['GRUB_SELECT slot='+slot,'ZUNO_FEX_READY sha256='+pin,'CONFIRM_MARKED slot='+slot,'HEALTHY slot='+slot+' version='+version,'LOGIN_ACTIVE']
    if picker_install:
        markers+=['ZUNO_UPDATE_UI SUBMITTED','ZUNO_TRUST VERIFIED manifest_sha256='+manifest+' payload_verity=1','INSTALL_WORKER_COMPLETE verified_exit=0','STAGE_COMPLETE inactive_ready=1 reboot_required=1','ZUNO_UPDATE_UI READY']
    else:
        markers+=['ZUNO_F14 EDITOR_ICON','notepad++.exe: OK','ZUNO_F15 LAUNCH','ZUNO_GUIDED ICON','ZUNO_WINDOWS LAUNCH']
        need(all(locate(shot(out,'inside'),archive.crop(b)) for b in ((129,262,187,274),(130,123,230,139))),'ZIP and member')
        need(trace.count('ZUNO_F15 LAUNCH')==trace.count('ZUNO_WINDOWS LAUNCH')==1,'single launches')
    if qa:markers+=['F16_SELECTED_'+('A' if slot=='B' else 'B')]
    ordered(trace,markers+['reboot: Power down'])
    need(not re.search(r'Kernel panic|Oops:|oom-kill:|Out of memory:|EXT4-fs error|SQUASHFS error|ZUNO_FEX_IMPORTED|ZUNO_GUIDED CONFIRMED|ZUNO_(WINDOWS|F15) (INSTALLED|REMOVED)|Failure to setup client|ZUNO_RC=[1-9]',trace),'boot health')
    if picker_install:
        subprocess.run(['qemu-img','check','-q',disk],check=True)
        need(Path(json.loads(subprocess.check_output(['qemu-img','info','--output=json',disk]))['full-backing-filename'])==parent,'update backing')
        result['disk']=sha(disk)
    else:result['disk']=disk_check(disk,parent)
    save(out/'result.json',result)
    print('PASS',label,slot,version,result['disk'],flush=True)
for label in sys.argv[2:]:
    phase,num=label.split('-')
    need(phase in ('stage','updated','rollback','fallback','cold','normal') and num.isdigit(),'phase')
    slot='B' if phase in ('updated','normal') else 'A'
    version='1.3.18' if slot=='B' else '1.3.17'
    failure=phase=='fallback'
    picker_install=phase=='stage' and mode=='signed'
    qa=phase in ('stage','updated') and not picker_install
    out=logs/label
    disk=disks/(label+'.qcow2')
    print('Starting',label,flush=True)
    if phase=='stage':
        if picker_install:
            parent=first
            frozen(first,start_hash)
            proof=read(hd/'signed-bundle-verification.json')
            need(proof['manifest_sha256']==manifest,'manifest')
            frozen(bulk/'media/managed-alpha.raucb',proof['bundle_sha256'])
        else:
            parent=preview
            frozen(parent,artifacts['preview.qcow2']['sha256'])
    else:parent=get(disks,logs,dict(updated='stage',normal='stage',rollback='updated',fallback='trial',cold='clean')[phase])
    if qa and phase=='stage' and mode=='preview' and int(num)>=3:
        fixture='stage-2-fixture'
        child=disks/(fixture+'.qcow2')
        record=read(logs/fixture/'lineage.json')
        need(record['parent']==parent.name and disk_check(child,parent)==record['disk']=='6934394c9356a32a6f45b37bcc7fd4105c56282651cb111bde06678f43c3034f','pre-boot snapshot')
        parent=child
    elif qa:
        rescue_hash(rescue)
        fixture=label+'-fixture'
        pressure['prepare']('arm64',disks,logs/fixture,parent,dict(package=rescue.parents[2],sha=rescue_hash))
        child=disks/(fixture+'.qcow2')
        save(logs/fixture/'lineage.json',dict(disk=disk_check(child,parent),parent=parent.name))
        parent=child
    result=dict(mode=mode,phase=phase,parent=parent.name,slot=slot,version=version,serial_fixture=qa)
    if qa:result['fixture']=fixture
    desktop['exercise']('arm64','desktop',label,str(parent.with_suffix('')),'reboot',location=(bulk/mode,hd/mode),
        workflow=flow,control_root=bulk,screenshot_dir=out,expected_slot=slot,expected_version=version,memory_mib=1024,failed_trial='1.3.18' if failure else None,
        qa_serial_setup=pressure['restore_boot'] if qa else None,update_folder=bulk/'media' if picker_install else None)
    verify()
