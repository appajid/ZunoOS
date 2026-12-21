"""Rebuild only the starting worker. Exercise two independent children of that root."""
from core06_lab import *
from f18_slotmemprobe import measure_stage
from f18_slotcut import cut_trial
import tarfile
import core06_signed_r2 as signed
need(signed_r2 and arch in arches,'target')
reference=read(good('slotmemprobe',arch)/'verified.json')
job=good('slotmembuild','both')
compiled=read(job/'verified.json')
original=read(scripts.parent/'evidence/c1-r1/candidate-identity.json')['architectures'][arch]['files']['zuno-update']
need(reference['updater']==original['sha256'] and reference['limits']==['max','67108864'],'legacy binary')
for x in (reference,compiled):
    need(x['index']==ipin and x['cms']==cpin,'candidate identity')
need(reference['binding']==packet['binding'] and reference['bundle']==packet['bundle'],'source match')
helper=scripts/'install-slot-updater.sh'
worker=scratch/('build-'+job.name)/'bin'/arch/'zuno-update'
tool=compiled['tools'][arch]
need(sha(helper)==compiled['installer'] and worker.resolve()==worker and not worker.stat().st_mode&0o222
     and sha(worker)==tool['hash']!=original['sha256'],'updater tool')
archive=work/'updater.tar'
with tarfile.open(archive,'x',format=tarfile.GNU_FORMAT) as tar:
    tar.add(worker,arcname='zuno-update')
    tar.add(helper,arcname='install.sh')
trial=folder/'trial.qcow2'
subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',seed,trial],check=True)
export=work/'artifacts'
export.mkdir()
cmd=(scripts/'slotmem-root.sh').read_text()
base_roots=read(good('slotrbreject',arch)/'verified.json')
refpath=good('slotrbreject',arch)/arch/'reject/control.log'
need(sha(refpath)==base_roots['control'] and base_roots['binding']==reference['binding'],'initial roots')
a,b=[re.search(r'([0-9a-f]{64})  /dev/vda'+n,refpath.read_text())[1] for n in ('4','5')]
for k,h in dict(BASE=a,OTHER=b,OLD=original['sha256'],NEW=tool['hash'],HELPER=compiled['installer']).items():
    cmd=cmd.replace('@'+k+'@',h)
log=out/'assembly.log'
text=assemble(cmd,[(trial,'qcow2','memory-child'),(archive,'raw','updater-tar')],log,export=export)
root=export/'trial.squashfs'
root.chmod(0o400)
h=sha(root)
need('UPDATER_ONLY_ROOT_OK' in text and h+'  /out/trial.squashfs' in text and stamp(seed)==before,'root packing')
trial.chmod(0o400)
lineage(trial,seed)
trial_stamp=stamp(trial)
changed=hash_root(trial,folder,root.stat().st_size,'A')
need(changed['prefix_sha256']==h and changed['partition_sha256']!=a,'A readback')
print(arch,'validated worker-only A variant',h,flush=True)
stats=measure_stage(trial)
need(stats['monitor']==reference['monitor'] and stats['updater']==tool['hash'] and not stats['killed']
     and stats['result']==0 and stats['limits']==['33554432','67108864'],'bounded worker')
def samples(path):
    return [list(map(int,l.split()[1:])) for l in path.read_text(errors='replace').splitlines()
            if re.fullmatch(r'MEM( \d+){10}',l)]
observations=samples(logs/'baseline/control.log')
need(max(x[-1] for x in observations)==0 and max(x[-2] for x in observations)==0,'worker hit hard limit')
write(out/'worker.json',stats)
print(arch,'bounded full staging',stats['peak_sample'],'no recorded hard-limit events',flush=True)
partial=cut_trial(trial)
need(partial['recovered_A']['partition_sha256']==changed['partition_sha256'] and partial['notes']==reference['notes'],'cut recovery')
write(out/'interruption.json',partial)
print(arch,'interruption, unchanged A and saved notes verified',flush=True)
picker=runpy.run_path(str(scripts/'first-picker-installer-1312.py'))
picker['desktop'](arch,'recovered','retry',location=(work,out),media_package=package,
                  update_manifest=manifest,updated_version='1.3.19')
pending=folder/'retry.qcow2'
confirmed=folder/'retry-B.qcow2'
lineage(pending,folder/'recovered.qcow2')
lineage(confirmed,pending)
t=boot(logs/'retry','A','1.3.10',['ZUNO_UPDATE_UI FILES count=1','ZUNO_UPDATE_UI SUBMITTED',
        'INSTALL_WORKER_BEGIN active=A bundle=managed-alpha-update.raucb','ZUNO_TRUST VERIFIED manifest_sha256='+manifest+' payload_verity=1',
        'INSTALL_WORKER_COMPLETE verified_exit=0','ZUNO_UPDATE_UI READY'])
need(t.count('INSTALL_WORKER_BEGIN')==t.count('ZUNO_UPDATE_UI SUBMITTED')==1,'single picker submit')
t=boot(logs/'retry-B','B','1.3.19')
need(t.index('CONFIRM_MARKED slot=B')<t.index('HEALTHY slot=B'),'B confirmation')
cold=files_boot(confirmed,'notes-B','B','1.3.19')
final=hash_root(cold,folder,record['root_bytes'],'B')
need(final==result('picker')['confirmed_B'] and hash_root(cold,folder,root.stat().st_size,'A')==changed,'final roots')
need(stamp(seed)==before and stamp(trial)==trial_stamp and stamp(rescue)==originals[rescue] and stamp(release/update(arch))==originals[release/update(arch)],'parents unchanged')
for f in logs.rglob('*.log'):
    need(not re.search('Memory cgroup out of memory|Killed process|oom-kill|SQUASHFS error|Kernel panic|worker query timed out',f.read_text(errors='replace')),'fault '+str(f))
signed.finish(parent=clean.name,binding=reference['binding'],bundle=packet['bundle'],variant=True,
              release=False,old=original['sha256'],tool=tool,monitor=stats,cut=partial,assembly=sha(log),
              A=changed,B=final,disk=stamp(cold),picker='confirmed B after retry',notes=reference['notes'])
print('PASS',arch,'engineering A to signed B after interruption')
