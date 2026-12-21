"""First signed desktop update from a fresh candidate installation."""
import sys
if sys.argv[1].startswith('slotr4live'):
    from core06_r4_live import *
elif sys.argv[1].startswith('slotr4'):
    from core06_signed_r4 import *
elif sys.argv[1].startswith('slotr3live'):
    from core06_r3_live import *
else:
    from core06_signed_r3 import *
clean,before,p=previous_run('clean','cold')
need(before['fresh'] and before['notes']==salvage['hashes'] and before['pin']==res['signed_pin_sha256'],'fresh baseline')
log=clean/arch/'install.log'
need(sha(log)==before['logs']['install'] and before['binding']+'  installed.binding' in log.read_text(),'binding readback')
s=asset(bundle)
folder=work/arch
folder.mkdir(parents=True)
(out/arch).mkdir()
(folder/p.name).symlink_to(p)
a=hash_root(p,folder,2**30,'A')
need(a==before['initial_A'] and a['partition_sha256']==meta['partition'],'starting root')
print('Verified signed candidate update, A baseline and recovery record',arch)
picker=runpy.run_path(str(scripts/'first-picker-installer-1312.py'))
picker['desktop'](arch,'cold','first-update',location=(work,out),media_package=package,
                  update_manifest=manifest,updated_version='1.3.19')
pending=folder/'first-update.qcow2'
confirmed=folder/'first-update-B.qcow2'
lineage(pending,p)
lineage(confirmed,pending)
t=boot(out/arch/'first-update','A','1.3.10',['ZUNO_UPDATE_UI FILES count=1','ZUNO_UPDATE_UI SUBMITTED',
        'INSTALL_WORKER_BEGIN active=A bundle=managed-alpha-update.raucb','ZUNO_TRUST VERIFIED manifest_sha256='+manifest+' payload_verity=1',
        'INSTALL_WORKER_COMPLETE verified_exit=0','ZUNO_UPDATE_UI READY'])
need(t.count('INSTALL_WORKER_BEGIN')==t.count('ZUNO_UPDATE_UI SUBMITTED')==1,'one update')
t=boot(out/arch/'first-update-B','B','1.3.19')
need('CONFIRM_MARKED slot=B' in t and t.index('CONFIRM_MARKED slot=B')<t.index('HEALTHY slot=B'),'confirmed')
print(arch,'one picker submission, checked update trust, B confirmation and login')
b=hash_root(confirmed,folder,record['root_bytes'],'B')
need(b['prefix_sha256']==record['root_sha256'],'B signed payload')
need(a==hash_root(confirmed,folder,2**30,'A'),'A preserved')
cold=files_boot(confirmed,'read-files','B','1.3.19')
need(stamp(p)==before['disk'] and stamp(package/bundle)==s,'unchanged sources')
finish(parent=clean.name,binding=before['binding'],manifest=manifest,bundle=assets[bundle],staged=stamp(pending),
       confirmed=stamp(confirmed),disk=stamp(cold),initial_A=a,confirmed_B=b,notes=before['notes'],desktop='1.3.19 B')
print('PASS',arch,'candidate desktop update to 1.3.19 B and cold file previews')
