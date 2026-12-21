"""Recover Personal files to an empty baseline child using two offline signed rescue boots."""
from core06_personal import *
transfer=folder/'private-transfer.img'
with transfer.open('xb') as f:f.truncate(32*1024**2)
target=folder/'restored.qcow2'
evidence={}
for phase in ('export','restore'):
    if phase=='restore':
        transfer.chmod(0o400)
        saved=sha(transfer)
        need(not os.path.lexists(target),'unused target only')
        subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',blank,target],check=True)
    salvage['rescue_copy'](arch,phase,rescue,src if phase=='export' else target,transfer,logs,keys)
    path=logs/(phase+'.log')
    t=verify_rescue(path,['STATE_OPEN','STEP_RC=0'])
    for filename,h in salvage['hashes'].items():
        need(t.count(h+'  '+filename)==2 and t.count(filename+': OK')==2,'file verification '+filename)
    if phase=='restore':
        need('/run/personal-state/zuno-user/maple.txt' in t and 'File exists' in t and
             t.rindex('File exists')<t.rindex('maple.txt: OK'),'no overwrite and original intact')
    evidence[phase]=sha(path)
    print(arch,phase,'both file hashes, owner and private permissions verified')
target.chmod(0o400)
lineage(target,blank)
need(sha(transfer)==saved,'read-only transfer')
cold=files_boot(target,'restored-files','A','1.3.10')
a=hash_root(cold,folder,2**30,'A')
need(a==prior['roots']['A'],'restored system unchanged')
complete(retry,cold,destination='1.3.10 A',source='1.3.19 B',logs=evidence,root_A=a,
         transfer=saved,collision_refused=True,uid=996,mode='0600')
print('PASS',arch,revision,'read-only export with recovery key, offline restore and cold previews')
