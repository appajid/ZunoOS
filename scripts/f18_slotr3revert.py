"""Roll back a confirmed candidate B child via RAUC and verify ordinary A boots."""
import sys
if sys.argv[1].startswith('slotr4live'):
    from core06_r4_live import *
elif sys.argv[1].startswith('slotr4'):
    from core06_signed_r4 import *
elif sys.argv[1].startswith('slotr3live'):
    from core06_r3_live import *
else:
    from core06_signed_r3 import *
prior,proof,p=previous_run('picker','read-files')
need(proof['manifest']==manifest and proof['bundle']==assets[bundle] and proof['notes']==salvage['hashes'],'signed B')
s=asset(img)
u=asset(bundle)
folder=work/arch
folder.mkdir(parents=True)
logs=out/arch
logs.mkdir()
media_dir=package/'media'/arch
select=folder/'select-A.qcow2'
control=runpy.run_path(str(scripts/'test-fresh-retention-ab.py'))['control']
control(arch,p,select,logs/'operator','B',{},read(scripts.parent/'config/c2-credentials.local.json')[arch],
        package_media=media_dir,running_version='1.3.19',rollback_to='A')
lineage(select,p)
t=trace(logs/'operator/instrument.log',['ZUNO_RESCUE_FS VERIFIED device=/dev/vda3 passes=5','ZUNO_RESCUE_READY arch='+arch,'STEP_RC=0','reboot: Power down'])
strict_fsck(t,'C2ROOT')
trace(logs/'operator/control.log',['GRUB_SELECT slot=B','HEALTHY slot=B version=1.3.19','GRUB_ORIGINAL_RESTORED','STEP_RC=0','ORDER=A B','STEP_RC=0','reboot: Power down'])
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
         expected_slot='A',expected_version='1.3.10',update_folder=media_dir,control_root=work,home_shutdown=True,screenshot_dir=logs/"restored")
final=folder/'restored.qcow2'
lineage(final,select)
t=boot(logs/'restored','A','1.3.10',['ZUNO_UPDATE_UI FILES count=1']*2)
need('INSTALL_WORKER_BEGIN' not in t and 'ZUNO_UPDATE_UI SUBMITTED' not in t,'cancel')
cold=files_boot(final,'files-A','A','1.3.10')
a=hash_root(cold,folder,2**30,'A')
b=hash_root(cold,folder,record['root_bytes'],'B')
need(a==proof['initial_A'] and b==proof['confirmed_B'] and b['prefix_sha256']==record['root_sha256'],'both root partition hashes')
need(stamp(package/img)==s and stamp(package/bundle)==u and stamp(p)==proof['disk'],'unchanged sources')
finish(parent=prior.name,binding=proof['binding'],operator='rauc status mark-active other',restored_A=a,retained_B=b,
       picker_review_cancel=True,disk=stamp(cold),notes=proof['notes'],desktop='1.3.10 A')
print('PASS',arch,'rollback to 1.3.10 A, picker cancel, saved file previews and both root hashes')
