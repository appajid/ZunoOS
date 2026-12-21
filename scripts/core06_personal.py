"""Run the common Personal recovery workflow against the selected signed revision."""
import sys
live_r3=sys.argv[1].startswith('slotr3live')
if live_r3:
    from core06_r3_live import *
    revision='R3'
else:
    from core06_signed_r2 import *
    revision='R2'
retry,prior,src=previous_run('retry','ordinary-2')
clean,initial,baseline=previous_run('clean','cold')
blank=baseline.with_name('installed.qcow2')
if live_r3:
    review=good('slotr3liveretryaudit','both')
    receipt=read(review/'verified.json')
    need(receipt['index']==ipin and receipt['cms']==cpin and receipt['jobs'][arch]==retry.name and
         sha(review/'audit.json')==receipt['audit']=='e4af28a494264db77a75c8a05a647611d16a20411ef2261f150ea9f89e10d045','signed retry review')
    reviewed=read(review/'audit.json')
    need(sha(review/'evidence.sha256')==reviewed['evidence'],'reviewed evidence list')
    hashes={name:h for h,name in (line.split('  ',1) for line in (review/'evidence.sha256').read_text().splitlines())}
    need(sha(retry/'verified.json')==hashes[os.path.relpath(retry/'verified.json',review)]
         and all(prior[k]==reviewed['results'][arch][k] for k in ('disk','chain','notes','roots','binding','manifest','signature'))
         and prior['roots']['A']['partition_sha256']==res['slot_a_partition_sha256']
         and prior['signature']==signer['signature'] and prior['roots']['A']==initial['initial_A'],'signed recovery lineage')
need(prior['notes']==initial['notes']==salvage['hashes'] and prior['binding']==initial['binding']
     and prior['manifest']==manifest and prior['bundle']==assets[bundle] and initial['fresh'] and
     prior['roots']['B']['prefix_sha256']==record['root_sha256'],'clean install and retry')
need(prior['chain'][0]==str(src) and prior['chain'][-1]==str(blank),'chain endpoints')
chain=json.loads(subprocess.check_output(['qemu-img','info','--output=json','--backing-chain',src]))
paths=[Path(x['filename']).resolve() for x in chain]
need([str(p) for p in paths]==prior['chain'] and all(p.is_relative_to(scratch) and
     not p.stat().st_mode & 0o222 for p in paths),'read-only parents')
rescue=package/img
stamps=[stamp(p) for p in paths]
media_stamp=asset(img)
keys=read(scripts.parent/'config/c2-credentials.local.json')[arch]
need(len({keys[k] for k in ('disk','login','recovery')})==3,'distinct test credentials')
folder=work/arch
logs=out/arch
folder.mkdir(parents=True)
logs.mkdir()
print(arch,'signed',revision,'index, rescue digest and retry B chain verified')
def verify_rescue(path,markers):
    t=trace(path,['ZUNO_RESCUE_FS VERIFIED device=/dev/vda3 passes=5','ZUNO_RESCUE_READY arch='+arch,*markers,'reboot: Power down'])
    strict_fsck(t,'C2ROOT')
    need('ZUNO_RESCUE REFUSED' not in t and 'STEP_RC=0' in t and not re.search(r'STEP_RC=(?!0\b)',t),'rescue checks')
    return t
def complete(parent,disk,**kwargs):
    need(stamps==[stamp(p) for p in paths] and stamp(rescue)==media_stamp,'unchanged signed inputs and backing disks')
    for child in folder.glob('*.qcow2'):
        need(not child.stat().st_mode & 0o222,'immutable child')
        subprocess.run(['qemu-img','check','-q','-f','qcow2',child],check=True)
    for log in logs.rglob('*.log'):
        salvage['session']['desktop']['host']['previous']['credentials_absent'](log,keys)
    if live_r3:
        kwargs.update(reviewed_retry=receipt['audit'],source_stamp=prior['disk'],source_chain=prior['chain'],
                      source_stamps=stamps,credentials_checked=True)
    finish(parent=parent.name,binding=prior['binding'],disk=stamp(disk),notes=prior['notes'],**kwargs)
