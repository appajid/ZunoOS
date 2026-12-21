"""Operator recovery on a disposable child, with a separate ordinary B login."""
from f18_slotupdate import *
from f18_vm import strict_fsck
inv,assets=inputs()
rescue_stamp=source(media(arch),assets)
job=good('slotlive',arch)
live=read(job/'verified.json')
p=scratch/job.name/arch/'cold.qcow2'
need(live['installed'] and live['cold']==stamp(p),'cold boot')
proof=read(good('slotupdate',arch)/'verified.json')
bundle,record=get_bundle(arch)
need(record==proof['record'],'picker proof')
area=scratch/task
folder=area/arch
folder.mkdir(parents=True)
logs=out/arch
logs.mkdir()
select=folder/'select-B.qcow2'
control=runpy.run_path(str(scripts/'test-fresh-retention-ab.py'))['control']
control(arch,p,select,logs/'operator','A',{},read(scripts.parent/'config/c2-credentials.local.json')[arch],
        package_media=package/'media'/arch,running_version='1.3.19',rollback_to='B')
lineage(select,p)
t=trace(logs/'operator/instrument.log',['ZUNO_RESCUE_FS VERIFIED device=/dev/vda3 passes=5','ZUNO_RESCUE_READY arch='+arch,'STEP_RC=0','reboot: Power down'])
strict_fsck(t,'C2ROOT')
trace(logs/'operator/control.log',['GRUB_SELECT slot=A','HEALTHY slot=A version=1.3.19','GRUB_ORIGINAL_RESTORED','STEP_RC=0','ORDER=B A','STEP_RC=0','reboot: Power down'])
print('Selected rollback on 1.3.19 A via RAUC',arch,flush=True)
def view(ui):
    ui.event('SYSTEM_SNAPSHOT valid=1',lambda:ui.q.key('f12'))
    need('version=1.3.16 slot=B' in ui.guest.wait('\n').decode(),'restored B')
    ui.snap('system')
    ui.event('ZUNO_UPDATE_UI FILES count=1',lambda:ui.q.key('u'))
    ui.snap('picker')
    ui.q.key('ret')
    time.sleep(.5)
    review=ui.snap('review').lower()
    need(name in review and 'install signed update' in review,'review signed update')
    ui.event('ZUNO_UPDATE_UI FILES count=1',lambda:ui.q.key('esc'))
    ui.snap('cancel')
    ui.event('SYSTEM_SNAPSHOT valid=1',lambda:ui.q.key('esc'))
    ui.q.key('esc')
    time.sleep(.5)
exercise=runpy.run_path(str(scripts/'fresh-apps-ui.py'))['exercise']
exercise(arch,'desktop','restored','select-B','reboot',location=(area,out),workflow=view,expected_slot='B',
    expected_version='1.3.16',update_folder=bundle.parent,control_root=area,home_shutdown=True,screenshot_dir=logs/'restored')
final=folder/'restored.qcow2'
lineage(final,select)
t=boot(logs/'restored','B','1.3.16',['ZUNO_UPDATE_UI FILES count=1']*2)
need('INSTALL_WORKER_BEGIN' not in t and 'ZUNO_UPDATE_UI SUBMITTED' not in t and 'CONFIRM_MARKED slot=B' in t,'cancel')
print(arch,'B confirmed, picker review and cancellation OK',flush=True)
a=hash_root(final,area,record['size'],'A')
b=hash_root(final,area,inv[arch]['root_bytes'],'B')
need(a==proof['A'] and b==proof['B'],'roots')
need(stamp(p)==live['cold'] and stamp(package/media(arch))==rescue_stamp,'unchanged source')
write(out/'verified.json',dict(A=a,B=b,command='rauc status mark-active other',restored='1.3.16 B',review_cancel=True,
    instrument=sha(logs/'operator/instrument.log'),control=sha(logs/'operator/control.log'),desktop=sha(logs/'restored/boot.log')))
print(arch,'PASS operator rollback and A/B readback')
