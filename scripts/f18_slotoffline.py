"""Recover files from confirmed 1.3.19 into a new blank-install child."""
from core06_files import *
p,inv,assets=frozen()
src=good('slotretry',arch)
clean=good('slotblank',arch)
source=scratch/src.name/arch/'ordinary-2.qcow2'
parent=scratch/clean.name/arch/'installed.qcow2'
ss=stamp(source)
ps=stamp(parent)
need(ss==read(src/'verified.json')['cold'] and ps==read(clean/'verified.json')['disk'],'recovery sources')
folder=work/arch
folder.mkdir(parents=True)
logs=out/arch
logs.mkdir()
rescue=release/media(arch)
s=verified_asset(arch,media,assets)
keys=read(scripts.parent/'config/c2-credentials.local.json')[arch]
transfer=folder/'private-transfer.img'
with transfer.open('xb') as f:f.truncate(32*1024**2)
target=folder/'restored.qcow2'
for phase in ('export','restore'):
    if phase=='restore':
        transfer.chmod(0o400)
        subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',parent,target],check=True)
    salvage['rescue_copy'](arch,phase,rescue,source if phase=='export' else target,transfer,logs,keys)
    t=trace(logs/(phase+'.log'),['ZUNO_RESCUE_FS VERIFIED device=/dev/vda3 passes=5','ZUNO_RESCUE_READY arch='+arch,'STATE_OPEN','reboot: Power down'])
    strict_fsck(t,'C2ROOT')
    for filename,h in salvage['hashes'].items():need(t.count(h+'  '+filename)>=2,'file '+filename)
    print(arch,phase,'both hashes and owner/mode checked')
target.chmod(0o400)
lineage(target,parent)
cold=files_boot(target,'restored-files','A','1.3.10')
need(stamp(source)==ss and stamp(parent)==ps and stamp(rescue)==s,'source media and disks unchanged')
write(out/'verified.json',dict(index=p['index'],arch=arch,source='1.3.19 B',destination='1.3.10 A blank child',recovery_unlock=True,
    rescue=assets[media(arch)],disk=stamp(cold),transfer=sha(transfer),uid=996,mode='0600',notes=salvage['hashes']))
print('PASS',arch,'recovery key read-only export and offline restore, cold boot previews')
