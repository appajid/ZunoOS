"""Restore only the injected test setting and retry through the real picker."""
from f18_slotrecovery import *
prev_recovery=good('slotback',arch)
previous_result=read(prev_recovery/'verified.json')
recovered=root/prev_recovery.name/arch/'cold-boot.qcow2'
need(previous_result['index']==ipin and previous_result['staged_stamp']==origstamp and
     previous_result['disk']==stamp(recovered) and previous_result['manifest']==manifest,'matching recovered lineage')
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
chain=audit(final,[folder/'retry.qcow2',folder/'recovered.qcow2',recovered,recovered.with_name('fallback.qcow2'),recovered.with_name('trial.qcow2')])
cold=files_boot(final,'ordinary-1','B',version)
cold=files_boot(cold,'ordinary-2','B',version)
after=read_roots(cold)
need(stamp(recovered)==previous_result['disk'] and after==previous_result['recovered'],'both partitions and frozen parent')
write(out/'verified.json',dict(arch=arch,index=ipin,installer_cms=cpin,manifest=manifest,chain=chain,disk=stamp(final),bundle=assets[update(arch)],
   rescue=assets[media(arch)],cold=stamp(cold),roots=after,fallback=prev_recovery.name,boots=['A recovered 1.3.10','B confirmed 1.3.19','B ordinary 1','B ordinary 2']))
print('PASS',arch,'retry and A/B readbacks')
