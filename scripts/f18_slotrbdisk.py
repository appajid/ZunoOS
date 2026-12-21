"""Reject wrong keys, verify encrypted bytes from rescue, then boot via both unlock methods."""
from core06_personal import *
recovery=runpy.run_path(str(scripts/'check-1312-r2-disk-recovery.py'))
refused=folder/'refused-1.qcow2'
d=logs/'refused-1'
d.mkdir()
recovery['refusal'](arch,src,refused,d)
lineage(refused,src)
t=trace(d/'boot.log',['GRUB_SELECT slot=B']+['No key available with this passphrase']*3+['M12_UNLOCK_FAILED_NO_DESKTOP'])
need(not re.search(r'M12_BOOT_TRIAL slot=. try=[1-9]',t) and 'LOGIN_ACTIVE' not in t,'no consumed trial or desktop')
print(arch,'three wrong disk attempts refused before login')
recovery['compare_refused_state'](arch,1,source=src,location=(work,out),candidate={'package':package,'sha':sha})
state=read(d/'encrypted-partition.json')
need(state['before_sha256']==state['after_sha256'] and state['allocated_overlay_bytes_in_partition']==0
     and state['bytes']==6979321856,'encrypted partition untouched')
verify_rescue(d/'compare.log',['PARTITION_before '+state['before_sha256'],'PARTITION_after '+state['after_sha256']])
print(arch,'read-only rescue comparison passed')
parent=refused
for label in ('recovery','ordinary'):
    recover=label=='recovery'
    parent=files_boot(parent,label,'B','1.3.19',recover=recover)
    markers=['GRUB_SELECT slot=B','M12_ENCRYPTED_STATE_UNLOCKED','GREETER_FRAME']
    if recover:markers.append('AUTH_DENIED')
    t=trace(logs/label/'boot.log',markers+['LOGIN_ACTIVE','DOCUMENT_OPEN bytes=24','DOCUMENT_OPEN bytes=22','reboot: Power down'])
    need(t.count('AUTH_DENIED')==int(recover) and t.count('M12_ENCRYPTED_STATE_UNLOCKED')==1 and
         t.count('LOGIN_ACTIVE')==1 and 'M12_UNLOCK_FAILED_NO_DESKTOP' not in t,'unlock and greeter')
b=hash_root(parent,folder,record['root_bytes'],'B')
need(b==prior['roots']['B'],'signed root unchanged')
complete(retry,parent,state=state,refused=3,account_refused=True,unlocks=['recovery','disk'],root_B=b)
print('PASS',arch,'disk refusal, recovery login, ordinary cold boot and both previews')
