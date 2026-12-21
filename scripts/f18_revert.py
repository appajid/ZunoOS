"""Use the project's RAUC operator procedure on a child of the confirmed B boot."""
from f18_desktop import *
from f18_vm import strict_fsck
import time
inv,assets=inputs()
prior=completed('picker',arch)
proof=read(prior/'verified.json')
p=root/prior.name/arch/'first-update-B.qcow2'
need(stamp(p)==proof['disk'] and proof['index']==ipin,'confirmed parent')
s=source(media(arch),assets)
u=source(update(arch),assets)
folder=work/arch
folder.mkdir(parents=True)
logs=out/arch
logs.mkdir()
media_dir=package/'media'/arch
select=folder/'select-A.qcow2'
control=runpy.run_path(str(scripts/'test-fresh-retention-ab.py'))['control']
control(arch,p,select,logs/'operator','B',{},read(scripts.parent/'config/c2-credentials.local.json')[arch],
        package_media=media_dir,running_version='1.3.16',rollback_to='A')
lineage(select,p)
t=trace(logs/'operator/instrument.log',['ZUNO_RESCUE_FS VERIFIED device=/dev/vda3 passes=5','ZUNO_RESCUE_READY arch='+arch,'STEP_RC=0','reboot: Power down'])
strict_fsck(t,'C2ROOT')
trace(logs/'operator/control.log',['GRUB_SELECT slot=B','HEALTHY slot=B version=1.3.16','GRUB_ORIGINAL_RESTORED','STEP_RC=0','ORDER=A B','STEP_RC=0','reboot: Power down'])
print('Operator rollback selected A on confirmed B child',arch)
def restored(ui):
    ui.event('SYSTEM_SNAPSHOT valid=1',lambda:ui.q.key('f12'))
    need('version=1.3.10 slot=A' in ui.guest.wait('\n').decode(),'restored A')
    ui.snap('system')
    ui.event('ZUNO_UPDATE_UI FILES count=1',lambda:ui.q.key('u'))
    ui.snap('picker')
    ui.q.key('ret')
    time.sleep(.5)
    review=ui.snap('review').lower()
    need('managed-alpha-update.raucb' in review and 'install signed update' in review,'review restored')
    ui.event('ZUNO_UPDATE_UI FILES count=1',lambda:ui.q.key('esc'))
    ui.snap('cancel')
    ui.event('SYSTEM_SNAPSHOT valid=1',lambda:ui.q.key('esc'))
    ui.q.key('esc')
    time.sleep(.5)
exercise=runpy.run_path(str(scripts/'fresh-apps-ui.py'))['exercise']
exercise(arch,'desktop','restored','select-A','reboot',location=(work,out),workflow=restored,
         expected_slot='A',expected_version='1.3.10',update_folder=media_dir)
final=folder/'restored.qcow2'
lineage(final,select)
t=boot(logs/'restored','A','1.3.10',['ZUNO_UPDATE_UI FILES count=1']*2)
need('INSTALL_WORKER_BEGIN' not in t and 'ZUNO_UPDATE_UI SUBMITTED' not in t,'cancel')
a=slot_a(final)
b=hash_root(final,folder,inv[arch]['root_bytes'],'B')
need(a==proof['initial_A'] and b==proof['confirmed_B'],'both root partition hashes')
need(stamp(package/media(arch))==s and stamp(package/update(arch))==u and stamp(p)==proof['disk'],'unchanged sources')
write(out/'verified.json',dict(index=ipin,picker=prior.name,operator='rauc status mark-active other',restored_A=a,retained_B=b,
      picker_review_cancel=True,disk=stamp(final)))
print('PASS',arch,'1.3.10 A restored, review cancelled, both roots unchanged')
