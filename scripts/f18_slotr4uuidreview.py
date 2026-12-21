"""Audit the original failure, reproduction and serialized trial-only evidence."""
from core06_r4_index import *
need(arch=='both','pair review')
sig,cpin=authenticate_r4()
basejob=good('slotr4uuidbase','amd64')
build=good('slotr4uuidcompile','both')
b=read(build/'verified.json')
orig=other/'slotr4liveclean-amd64-1/amd64/install.log'
v=read(basejob/'verified.json')
need(v['prior']==sha(orig) and 'M12_INSTALL_REFUSED /usr/sbin/tune2fs failed (exit status: 1)' in orig.read_text(),'original')
evidence=[orig,index_path,sigpath,Path(__file__)]
for d,key,cycle in [(other/'slotr4uuidbase-amd64-2','reproduction',6),(basejob,'log',3)]:
    log=d/'probe.log'
    text=log.read_text(errors='replace')
    need(v[key]==sha(log),'reproduction digest')
    part=re.search(r'No such file or directory while trying to open (/dev/loop[0-9]+p3)',text)[1]
    trace(log,['BASE_OK_'+str(cycle-1),'No such file or directory while trying to open '+part,
               'BASE_FAIL_'+str(cycle)+' rc=1',part,'END_CHECK','reboot: Power down'])
    strict_fsck(text.replace('ZUNO_RESCUE# e2fsck ', 'e2fsck '),'ZUNOBOOT')
    evidence.append(log)
log=build/('build-'+build.name+'.log')
need(sha(log)==b['log'] and b['recipe']==sha(scripts/'compile-slotuuid.sh'),'build')
evidence.extend([log,scripts/'compile-slotuuid.sh',scripts/'rehearse-1311-clean-install.py'])
for name,digest0 in b['sources'].items():
    file=scripts.parent/'installer'/name
    need(sha(file)==digest0,'unchanged source')
    evidence.append(file)
runs=[]
jobs=[basejob,build]
records={}
rows=[]
for cpu,label in [('arm64','ARM64'),('amd64','x86-64')]:
    d=good('slotr4uuidtest',cpu)
    jobs.append(d)
    t=read(d/'verified.json')
    tool=b['tools'][cpu]
    need(t['build']==build.name and t['binary']==tool['hash'] and t['variant_bytes']==tool['bytes']
         and t['fresh'] and t['variant'] and t['desktop']=='1.3.10 A' and t['cycles']==32
         and t['export_bytes']==9332326400 and t['fsck_passes']==[5,5],'test identity')
    for name,h in t['transcripts'].items():
        path=d/name
        need(path.resolve()==path and sha(path)==h,'guest transcript')
        trace(path,[])
        evidence.append(path)
    guest=d/cpu
    text=trace(guest/'install.log',['TEST_VARIANT_LOADED','UUID_STRESS_BEGIN','UUID_TEST_OK 32','UUID_STRESS_DONE',
        'ZUNOBOOT: ','/usr/bin/zuno-install: OK','TEST_VARIANT_ACTIVE','ZUNO_TRUST RESCUE_PIN_VERIFIED',
        'M12_INSTALL_PHASE copy_verified','M12_BOOT_UUID_VERIFIED waits=','M12_INSTALL_COMPLETE','PROVISION_RC=0',
        'BINDING_CREATED sha256='+t['binding'],t['binding']+'  installed.binding','FULL_EXPORT_MATCH','reboot: Power down'])
    strict_fsck(text,'ZUNOBOOT')
    waits=list(map(int,re.findall(r'M12_BOOT_UUID_VERIFIED waits=(\d+)',text)))
    need(text.count('M12_BOOT_UUID_STAGED')==33 and waits==t['waits'] and len(waits)==33 and all(0<=i<=80 for i in waits) and
         re.findall(r'UUID_TEST_OK (\d+)',text)==list(map(str,range(1,33))),'UUID coverage')
    for view in ('seed','cold'):
        trace(guest/view/'boot.log',['ZUNO_ROOT VERIFIED slot=A','M12_ENCRYPTED_STATE_UNLOCKED','HEALTHY slot=A','reboot: Power down'])
    for name,value in [('maple.txt','Silver clouds over water'),('willow.txt','Amber leaves in autumn')]:
        note=guest/'cold'/name
        need(value in ' '.join(note.read_text().split()) and t['notes'][name]==digest(value.encode()),'visible cold notes')
        evidence.append(note)
    records[cpu]=t
    rows.append(f"| [{label}]({(d/'verified.json').as_uri()}) | {tool['tests']} | 32/32 | {sum(w>0 for w in waits[:-1])} | {max(waits[:-1])*25} ms | {waits[-1]*25} ms | {t['variant_bytes']-t['original_bytes']:+,} B |")
need(records['arm64']['binding']!=records['amd64']['binding'],'distinct bindings')
for d in jobs:
    r=read(d/'verified.json')
    need(r['index']==ipin and r['cms']==cpin and r['candidate']==cid and not r['release'] and r['physical_arm64']=='pending','scope')
    evidence.append(d/'verified.json')
for d in other.glob('slotr4uuid*-*-*'):
    if d==out or not (d/'serial.json').exists():continue
    s=read(d/'serial.json')
    need(s['task']==d.name and s['samples'] and not s['collisions'],'queue isolation')
    runs.append(s)
    evidence.extend([d/'serial.json',d/'console.log'])
runs.sort(key=lambda s:s['start'])
need(all(a['end']<b_['start'] for a,b_ in zip(runs,runs[1:])),'timing')
need([s['task'] for s in runs if s['status']==0 and not s['task'].startswith('slotr4uuidbuild-')]==[j.name for j in jobs],'successful stage order')
need(authenticate_r4()==(sig,cpin) and frozen_r4()==(frozen,pins),'stable package')
prior=other/'slotr4uuidtest-arm64-1/arm64/install.log'
need('No such file or directory while trying to open /dev/loop0p3' in prior.read_text() and
     'PROVISION_RC=1' in prior.read_text(),'failed readiness-only trial preserved')
evidence.extend([prior,scripts/'f18_slotr4uuidtest.py',scripts/'f18_slotr4uuidbase.py',scripts/'f18_slotr4uuidbuild.py'])
audit=out/'audit.json'
write(audit,dict(cms=cpin,index=ipin,package=str(r4),candidate=cid,stages=[d.name for d in jobs],queue=runs,
    tests=records,arch=arch,physical_arm64='pending',release=False,variant=True))
evidence.append(audit)
sums=out/'evidence.sha256'
write(sums,''.join(f'{sha(f)}  {f}\n' for f in evidence))
for line in sums.read_text().splitlines():
    need(sha(Path(line[66:]))==line[:64],'evidence readback')
report=out/'Verified-results.md'
test_rows=chr(10).join(rows)
run_rows=chr(10).join(f"| [{s['task']}](../{s['task']}/serial.json) | {s['start'][11:19]} | {s['end'][11:19]} | {'completed' if not s['status'] else 'excluded'} |" for s in runs)
write(report,f"""# CORE-06 · Boot filesystem UUID assignment

**Engineering validation on ZunoOS 1.3.19 R4** · Private Managed Alpha

The patched installer ran from temporary guest storage. The signed R4 installer on Seagate remains unchanged. The signed package still needs a successor containing this fix. Physical ARM64 remains pending.

## Diagnosis

The [original x86-64 failure]({orig.as_uri()}) occurred after a verified copy and before recovery binding. The installer reported tune2fs status 1 and discarded stderr. A previous copy-on-write check found a readable boot filesystem. The original cause cannot be reconstructed with certainty.

Two serial tests on disposable children of the preserved x86-64 workspace reproduced status 1 on [cycle 6](../slotr4uuidbase-amd64-2/probe.log) and [cycle 3](../slotr4uuidbase-amd64-3/probe.log). The utility could not open the loop partition by name. The node was visible immediately afterward and e2fsck completed all five passes. The first trace was initially excluded because the serial prompt prefixed the e2fsck header. The parser now handles that exact prefix and rechecks the full trace. An earlier harness routing error occurred before boot.

The first patch waited for the device and checked the superblock. It passed 32 ARM64 exercises but the [full installation]({prior.as_uri()}) still failed to open the device inside tune2fs. The initial build and that trial are excluded from the fix results. The evidence establishes an intermittent path lookup failure. It does not identify a particular kernel event as its cause.

## Revised installer

The installer validates partition 3 geometry and the ZUNOBOOT superblock, then changes the UUID once on an unnamed, private ext4 scratch file before loop attachment. It verifies a changed, nonzero UUID, writes back changed 128 KiB chunks, flushes and verifies the disk image. It also checks the attached partition identity and UUID before mounting. The read-only readiness check can wait up to 80 times in 25 ms increments for ENOENT or ENXIO. Errors during the UUID change are terminal. The copy step uses two 128 KiB buffers and reserves up to 64 MiB of additional temporary disk space. These sizes describe the algorithm, not measured peak RAM.

| Guest | Rust tests | Stress cycles | Cycles needing a wait | Longest requested sleep per cycle | Install sleep | Installer size change |
|---|---:|---:|---:|---:|---:|---:|
{test_rows}

Each stress cycle used the same Rust module as the installer and read back the UUID after attaching the disk. Each guest then passed a read-only five-pass boot filesystem check and one full installation on a fresh virtual disk. Each installation verified its rescue template, boot UUID, recovery binding and complete 9,332,326,400-byte export. The installed 1.3.10 A root matched the expected hash. Files saved and reopened maple.txt and willow.txt after a cold boot. These checks cover the initial installation. Signed replacement media and its update and rollback checks remain pending.

## Serialized evidence

| Job | Start IST | End IST | Process result |
|---|---|---|---|
{run_rows}

No overlap was detected. The build named uuidbuild compiled the excluded first approach. The build named uuidcompile produced the tested installer. [Audit](audit.json) · [Evidence SHA-256](evidence.sha256)

R4 release index SHA-256 `{ipin}`

R4 public CMS SHA-256 `{cpin}`
""")
write(out/'verified.json',dict(candidate=cid,arch=arch,index=ipin,cms=cpin,variant=True,release=False,physical_arm64='pending',
    report=sha(report),audit=sha(audit),evidence=sha(sums),count=len(evidence),jobs=[d.name for d in jobs]))
print('Verified both disposable trials and',len(evidence),'checksums')
