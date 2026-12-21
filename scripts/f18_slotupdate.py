"""Use the confirmed R2 B desktop to install the signed A update on a fresh overlay."""
from f18_slotsign import *
def get_bundle(cpu):
    job=good('slotsign','both')
    proof=read(job/'verified.json')
    value=proof['architectures'][cpu]
    path=scratch/job.name/cpu/name
    need(proof['request']==request and proof['leaf']==leaf and path.resolve()==path and str(path)==value['path']
        and sha(path)==value['bundle_sha256'] and not path.stat().st_mode&0o222,'signed bundle')
    return path,value
def update_a():
    inv,_=inputs()
    picker=completed('picker',arch)
    prior=read(picker/'verified.json')
    parent=root/picker.name/arch/'first-update-B.qcow2'
    need(stamp(parent)==prior['disk'] and prior['index']==ipin and prior['confirmed_B']['prefix_sha256']==inv[arch]['root_sha256'],'parent')
    bundle,record=get_bundle(arch)
    initial=stamp(bundle)
    area=scratch/task
    folder=area/arch
    folder.mkdir(parents=True)
    logs=out/arch
    logs.mkdir()
    def select(ui):
        ui.event('SYSTEM_SNAPSHOT valid=1',lambda:ui.q.key('f12'))
        need('version=1.3.16 slot=B' in ui.guest.wait('\n').decode() and '1.3.16' in ui.snap('system'),'source desktop')
        ui.event('ZUNO_UPDATE_UI FILES count=1',lambda:ui.q.key('u'))
        ui.snap('picker')
        ui.q.key('ret')
        time.sleep(.5)
        review=ui.snap('review').lower()
        need(name in review and 'install signed update' in review,'review dialog')
        ui.event('ZUNO_UPDATE_UI SUBMITTED',lambda:ui.q.key('ret'))
        ui.guest.wait('ZUNO_TRUST VERIFIED manifest_sha256='+record['manifest']+' payload_verity=1',timeout=600)
        ui.guest.wait('INSTALL_WORKER_COMPLETE verified_exit=0',timeout=600)
        for _ in range(60):
            ui.event('ZUNO_DESKTOP CONTROL_REPLY',lambda:ui.q.key('r'))
            if b'ZUNO_UPDATE_UI READY' in ui.guest.log.read_bytes():break
            time.sleep(1)
        else:raise ValueError('desktop completion')
        need('update verified' in ui.snap('ready').lower(),'visible update result')
        ui.event('SYSTEM_SNAPSHOT valid=1',lambda:ui.q.key('esc'))
        ui.q.key('esc')
        time.sleep(.5)
    exercise=runpy.run_path(str(scripts/'fresh-apps-ui.py'))['exercise']
    exercise(arch,'desktop','install',str(parent.with_suffix('')),'reboot',location=(area,out),expected_slot='B',
             expected_version='1.3.16',update_folder=bundle.parent,workflow=select,memory_mib=4096,
             screenshot_dir=logs/'install',control_root=area,home_shutdown=True)
    p=folder/'install.qcow2'
    lineage(p,parent)
    t=boot(logs/'install','B','1.3.16',['ZUNO_UPDATE_UI FILES count=1','ZUNO_UPDATE_UI SUBMITTED',
        'INSTALL_WORKER_BEGIN active=B bundle='+name,'ZUNO_TRUST VERIFIED manifest_sha256='+record['manifest']+' payload_verity=1',
        'INSTALL_WORKER_COMPLETE verified_exit=0','ZUNO_UPDATE_UI READY'])
    need(t.count('INSTALL_WORKER_BEGIN')==t.count('ZUNO_UPDATE_UI SUBMITTED')==1 and 'reboot: Restarting system' not in t,'single review')
    print(arch,'signed picker install complete, checking partitions',flush=True)
    a=hash_root(p,area,record['size'],'A')
    b=hash_root(p,area,inv[arch]['root_bytes'],'B')
    need(a['prefix_sha256']==record['root'] and b==prior['confirmed_B'] and stamp(parent)==prior['disk'] and stamp(bundle)==initial,'installed readback')
    write(out/'verified.json',dict(arch=arch,record=record,A=a,B=b,disk=stamp(p),log=sha(logs/'install/boot.log')))
    print('PASS',arch,'signed B to A staged, B unchanged')
if __name__=='__main__':update_a()
