"""Restore only the injected test setting and retry through the real picker."""
from core06_r3_recovery import *
prev_recovery,previous_result,recovered=previous_run('back','files-A')
need(previous_result['parent']==prev.name and previous_result['binding']==proof['binding'] and
     previous_result['staged_stamp']==origstamp and previous_result['manifest']==manifest,'matching recovered lineage')
if r4:
    auto,receipt=signed_job('auto','both')
    need(sha(auto/'audit.json')==receipt['audit'] and receipt['jobs'][arch]==prev_recovery.name
         and receipt['reviewed']==accepted['audit'],'accepted R4 rollback')
elif live:
    auto=good('slotr3liveauto','both')
    receipt=read(auto/'verified.json')
    need(receipt['index']==ipin and receipt['cms']==cpin and receipt['candidate']==cid
         and receipt['jobs'][arch]==prev_recovery.name and sha(auto/'audit.json')==receipt['audit']
         and receipt['physical_arm64']=='pending' and not receipt['release'],'signed R3 automatic recovery')
else:
    auto,receipt=prior_job('auto','both')
    need(sha(auto/'audit.json')==receipt['audit']=='a2dd0c4c65f4889f1886a21f3bf21a30a150dd53cb9e7ee4c12595b597d5cd9e'
         and receipt['jobs'][arch]==prev_recovery.name and receipt['request']==request_id,'accepted fallback')
verified=read(auto/'audit.json')
need(verified['evidence']==sha(auto/'evidence.sha256'),'fallback records')
proofs={name:value for value,name in (line.split('  ',1) for line in (auto/'evidence.sha256').read_text().splitlines())}
need(sha(prev_recovery/'verified.json')==proofs[os.path.relpath(prev_recovery/'verified.json',auto)],'recovery receipt')
need(previous_result['notes']==proof['notes'] and previous_result['source_stamps']==source_stamps and
     previous_result['recovered']==verified['results'][arch]['roots'] and previous_result['chain'][0]==str(recovered),'frozen A')
ancestors=[Path(p) for p in previous_result['chain']]
frozen=[stable(p) for p in ancestors]
need(read_roots(recovered)==previous_result['recovered'],'recovered roots')
print(arch,'verified recovered A and both partitions against automatic rollback evidence')
trial['audit_boot_logs'](prev_recovery/arch,trial_version=version)
clear=runpy.run_path(str(scripts/'retry-clean-package-1312-r2.py'))['clear_fault']
clear(arch,folder,logs,recovered,original,media_package=package)
rescue_boot('clear-fault.log','GRUB_CONFIG_RESTORED_RECOVERED_ENV_PRESERVED')
print(arch,'B test mask removed, recovered boot order and counters preserved')
desktop=runpy.run_path(str(scripts/'first-picker-installer-1312.py'))['desktop']
desktop(arch,'recovered','retry',location=(work,out),media_package=package,update_manifest=manifest,updated_version=version)
t=boot(logs/'retry','A','1.3.10',['ZUNO_UPDATE_UI FILES count=1','ZUNO_UPDATE_UI SUBMITTED',
       'INSTALL_WORKER_BEGIN active=A bundle=managed-alpha-update.raucb','ZUNO_TRUST VERIFIED manifest_sha256='+manifest+' payload_verity=1',
       'INSTALL_WORKER_COMPLETE verified_exit=0','ZUNO_UPDATE_UI READY'])
need(t.count('INSTALL_WORKER_BEGIN')==t.count('ZUNO_UPDATE_UI SUBMITTED')==1 and 'reboot: Restarting system' not in t,'single retry')
b=boot(logs/'retry-B','B',version)
need('CONFIRM_MARKED slot=B' in b and b.index('CONFIRM_MARKED slot=B')<b.index('HEALTHY slot=B') and
     'INSTALL_WORKER_BEGIN' not in b and 'reboot: Restarting system' not in b and
     'Requested from slot A' in (logs/'retry-B/system.txt').read_text(),'B confirmed')
print(arch,'picker retry, confirmed B and graphical login')
final=folder/'retry-B.qcow2'
first=files_boot(final,'ordinary-1','B',version)
cold=files_boot(first,'ordinary-2','B',version)
chain=audit(cold,[first,final,folder/'retry.qcow2',folder/'recovered.qcow2',recovered,
        recovered.with_name('cold-boot.qcow2'),recovered.with_name('fallback.qcow2'),recovered.with_name('trial.qcow2')])
after=read_roots(cold)
need(stamp(recovered)==previous_result['disk'] and after==previous_result['recovered'],'both partitions and recovered parent')
need(chain[5:]==previous_result['chain'] and frozen==[stable(p) for p in ancestors],'unchanged recovered branch')
for name in ('ordinary-1','ordinary-2'):
    log=boot(logs/name,'B',version)
    need(log.count('CONFIRM_MARKED slot=B')==1 and 'INSTALL_WORKER_BEGIN' not in log and 'reboot: Restarting system' not in log,'ordinary confirmation')
files={str(p.relative_to(logs)):sha(p) for p in sorted(logs.rglob('*')) if p.is_file()}
finish(logs=files,rollback_audit=receipt['audit'],recovered_stamp=previous_result['disk'],parent=prev_recovery.name,binding=proof['binding'],manifest=manifest,bundle=assets[bundle],chain=chain,
       roots=after,disk=stamp(cold),notes=proof['notes'],boots=['A recovered 1.3.10','B confirmed 1.3.19','B ordinary 1','B ordinary 2'])
print('PASS',arch,'picker retry, saved notes across two ordinary B boots and A/B readbacks')
