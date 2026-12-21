"""Start R3 fault injection on the frozen, pre-confirmation B child, never the healthy B disk."""
import sys
live=sys.argv[1].startswith('slotr3live')
r4=sys.argv[1].startswith('slotr4')
if r4:
    from core06_signed_r4 import *
elif live:
    from core06_r3_live import *
    def check_sources():
        need(frozen_r3()==(frozen,pins),'signed package preserved')
else:
    from core06_signed_r3 import *
version='1.3.19'
trial=runpy.run_path(str(scripts/'test-picker-1312-auto-rollback.py'))
prev,proof,_=previous_run('picker','read-files')
clean,install,installed=previous_run('clean','cold')
if live:
    review_job=good('slotr3livesummary','both')
    summary=read(review_job/'verified.json')
    need(summary['index']==ipin and summary['cms']==cpin and
         sha(review_job/'SHA256SUMS')==summary['checksums']=='41c74710ed52e23b085704710b5e0d8d383f0d99300533d9e71a990d4cc3ee6d','signed installation review')
    checks={name:value for value,name in (line.split('  ',1) for line in (review_job/'SHA256SUMS').read_text().splitlines())}
    for f in (prev/'verified.json',prev/arch/'first-update/boot.log',clean/'verified.json',review_job/'verification.json'):
        need(sha(f)==checks[os.path.relpath(f,review_job)],'signed rehearsal input '+str(f))
    baseline=read(review_job/'verification.json')
    need(baseline['results'][arch]['picker']==proof and baseline['results'][arch]['clean']==install,'fresh chain')
    accepted={'audit':checks['verification.json']}
else:
    review_job,accepted=(signed_job if r4 else prior_job)('review','both')
    need(accepted['request']==request_id and sha(review_job/'audit.json')==accepted['audit']==
         ('0199ce836e77345a8b63f2242546720085d56e52af9d8c18e3c1cda22b47c5a1' if r4 else 'aa4a35e3ba8e8bbfdc8668b230cf6e3093809520daa44c4fdd2d9c30c2df4462'),'signed installer review')
    baseline=read(review_job/'audit.json')
    need(sha(review_job/'evidence.sha256')==baseline['evidence'],'evidence list')
    checks={name:value for value,name in (line.split('  ',1) for line in (review_job/'evidence.sha256').read_text().splitlines())}
    for f in (prev/'verified.json',prev/arch/'first-update/boot.log',clean/'verified.json',seal/'verified.json'):
        need(sha(f)==checks[os.path.relpath(f,review_job)],'reviewed source '+str(f))
need(pair()[arch]==signer and proof['parent']==clean.name and proof['binding']==install['binding']
     and install['fresh'] and install['pin']==signer['pin'] and proof['manifest']==manifest and
     proof['bundle']==assets[bundle] and proof['notes']==install['notes']==salvage['hashes']
     and proof['initial_A']==install['initial_A'] and proof['initial_A']['partition_sha256']==meta['partition'],'candidate identity')
original=scratch/prev.name/arch/'first-update.qcow2'
seed=installed.with_name('seed.qcow2')
blank=installed.with_name('installed.qcow2')
source_disks=[original,installed,seed,blank]
source_stamps=[stable(p) for p in source_disks]
origstamp=source_stamps[0]
need(origstamp==proof['staged'],'pending trial')
for p,parent in zip(source_disks,source_disks[1:]):lineage(p,parent)
trace(prev/arch/'first-update/boot.log',['GRUB_SELECT slot=A','ZUNO_TRUST VERIFIED manifest_sha256='+manifest+' payload_verity=1',
     'INSTALL_WORKER_COMPLETE verified_exit=0','ZUNO_UPDATE_UI READY','reboot: Power down'])
print('Signed', 'R4' if r4 else 'R3', 'provenance and pending B chain verified',arch)
media_stamps={k:asset(k) for k in (img,bundle)}
rescue=package/img
bundle_path=package/bundle
folder=work/arch
logs=out/arch
folder.mkdir(parents=True)
logs.mkdir()
def rescue_boot(name,marker):
    t=trace(logs/name,['ZUNO_RESCUE_FS VERIFIED device=/dev/vda3 passes=5','ZUNO_RESCUE_READY arch='+arch,marker,'STEP_RC=0','reboot: Power down'])
    strict_fsck(t,'C2ROOT')
    return t
def read_roots(disk):
    a=hash_root(disk,folder,2**30,'A')
    b=hash_root(disk,folder,record['root_bytes'],'B')
    need(a==proof['initial_A'] and b==proof['confirmed_B'] and b['prefix_sha256']==record['root_sha256'],'partition identity')
    return dict(A=a,B=b)
def audit(final,parents):
    expected=[final,*parents,*source_disks]
    chain=json.loads(subprocess.check_output(['qemu-img','info','--backing-chain','--output=json',final]))
    need([Path(x['filename']).resolve() for x in chain]==expected,'backing chain')
    for p in expected:
        stable(p)
        if p.parent==folder:subprocess.run(['qemu-img','check','-q','-f','qcow2',p],check=True)
    need([stable(p) for p in source_disks]==source_stamps,'preserved sources')
    check_sources()
    return [str(p) for p in expected]
