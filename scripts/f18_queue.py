"""Serial queue shared with F17. Preserve every attempt. Ignore no collisions."""
import datetime, fcntl, json, os, subprocess, sys, time, re
from pathlib import Path
os.umask(0o077)
sea=Path('/Volumes/Seagate')
base=Path('/Volumes/Macintosh HD2/ZunoOS/build')
slot_queue=any(a.startswith('slot') for a in sys.argv[1:])
assert all(a.startswith('slot')==slot_queue for a in sys.argv[1:])
out=base/('slot-confirmation-1319-r1' if slot_queue else 'managed-alpha-1316-index-r2')
assert sea.is_mount() and base.parents[1].is_mount() and not out.is_symlink()
lock=(sea/'ZunoOS-f17-isolated-r1/serial.lock').open()
fcntl.flock(lock,fcntl.LOCK_EX)
out.mkdir(exist_ok=True)
def now():return datetime.datetime.now().astimezone().isoformat(timespec='seconds')
def active(pid=None):
    table={}
    for row in subprocess.check_output(['ps','-axo','pid=,ppid=,comm='],text=True).splitlines():
        v=row.split(None,2)
        if len(v)==3:table[int(v[0])]=(int(v[1]),Path(v[2]).name)
    def own(n):
        for _ in range(12):
            if n==pid:return True
            if n not in table:break
            n=table[n][0]
        return False
    return [(n,name,own(n)) for n,(_,name) in table.items() if name.startswith('qemu-') or name in ('shasum','sha256sum','fsck.ext4','e2fsck','qemu-img')]
for task in sys.argv[1:]:
    assert re.fullmatch('(stage|build|boot|freeze|preflight|check|kit|seal|verify|signed|receipt|clean|picker|revert|finish|fallback|retry|recovery|review|feedback|decision|names|consolidate|probe|fixture|late|series|qualify|confirmreport|slotbuild|slotboot|slotkit|slotsign|slotupdate|slotrestore|slotrecord|slotlive|slotfreeze|slotcheck|slotindex|slotcms|slotblank|slotbind|slottool|slotprobe|slotfirst|slotreject|slotcut|slotback|slotretry|slotoffline|slotreview|slotrbstage|slotrbmake|slotrbboot|slotrbtest|slotrbguard|slotrbinstall|slotrbfreeze|slotrbcheck|slotrbkit|slotrbreport|slotrbreplay|slotrbcms|slotrbclean|slotrbpicker|slotrbrevert|slotrbsummary|slotrbback|slotrbretry|slotrbauto|slotrbdisk|slotrbfiles|slotrbrestoreaudit|slotrbreject|slotrbcut|slotrbaccept|slotmemprobe|slotmembuild|slotmemfix|slotmemreview|slotr3stage|slotr3make|slotr3boot|slotr3kit|slotr3auth|slotr3seal|slotr3clean|slotr3memory|slotr3picker|slotr3revert|slotr3review|slotr3back|slotr3auto|slotr3retry|slotr3retryaudit|slotr3freeze|slotr3check|slotr3indexkit|slotr3replay|slotr3cms|slotr3cmsaudit|slotr3liveclean|slotr3livepicker|slotr3liverevert|slotr3livesummary|slotr3liveback|slotr3liveauto|slotr3liveretry|slotr3liveretryaudit|slotr3livedisk|slotr3livefiles|slotr3liverestoreaudit|slotr3livereject|slotr3livecut|slotr3livecontrolaudit|slotr3rootcheck|slotr3accept|slotr3guardbuild|slotr3guardboot|slotr3guardfault|slotr3guardreview|slotr4probe|slotr4make|slotr4boot|slotr4trial|slotr4fault|slotr4kit|slotr4auth|slotr4seal|slotr4clean|slotr4picker|slotr4integrity|slotr4revert|slotr4review|slotr4back|slotr4auto|slotr4retry|slotr4retryaudit|slotr4freeze|slotr4check|slotr4indexkit|slotr4replay|slotr4cms|slotr4cmsaudit|slotr4liveclean|slotr4livepicker|slotr4liverevert|slotr4livesummary|slotr4liveprobe|slotr4uuidbase|slotr4uuidbuild|slotr4uuidcompile|slotr4uuidtest|slotr4uuidreview|slotr5make|slotr5install|slotr5freeze|slotr5check|slotr5indexkit|slotr5locate|slotr5negative|slotr5control|slotr5handoff|slotr5replay|slotr5cms|slotr5cmsaudit)-(both|amd64|arm64)-[0-9]+',task)
    d=out/task
    d.mkdir()
    since=time.monotonic()
    while time.monotonic()-since<15:
        if active():since=time.monotonic()
        time.sleep(1)
    record=dict(start=now(),task=task,samples=0,collisions=[])
    print(now(),task,'start')
    script={'slotrbreject':'slotreject','slotrbcut':'slotcut',
            'slotr3livereject':'slotreject','slotr3livecut':'slotcut'}.get(task.split('-')[0],task.split('-')[0])
    if script=='slotr4uuidcompile':script='slotr4uuidbuild'
    if script in ('slotr4liveclean','slotr4livepicker','slotr4liverevert'):
        script=script.replace('slotr4live','slotr3')
    if script in ('slotr4clean','slotr4picker','slotr4revert','slotr4back','slotr4retry'):
        script=script.replace('slotr4','slotr3')
    if script=='slotr4integrity':
        script='slotr4fault'
    if script in ('slotr3liveclean','slotr3livepicker','slotr3liverevert','slotr3liveback','slotr3liveretry'):
        script=script.replace('slotr3live','slotr3')
    if script in ('slotr3livedisk','slotr3livefiles','slotr3liverestoreaudit'):
        script=script.replace('slotr3live','slotrb')
    with (d/'console.log').open('xb') as log:
        p=subprocess.Popen([sys.executable,'-Bu',Path(__file__).with_name('f18_'+script+'.py'),task],
                          stdout=log,stderr=subprocess.STDOUT)
        while p.poll() is None:
            jobs=active(p.pid)
            if any(not j[2] for j in jobs) or sum(j[1].startswith('qemu-system') for j in jobs)>1:
                record['collisions'].append([now(),jobs])
            record['samples']+=1
            time.sleep(1)
    record.update(end=now(),status=p.returncode)
    (d/'serial.json').write_text(json.dumps(record,indent=2)+'\n')
    print(now(),task,p.returncode,'overlaps',len(record['collisions']))
    if p.returncode or record['collisions']:sys.exit(1)
    if slot_queue:
        subprocess.run([sys.executable,'-B',Path(__file__).with_name('roadmap_progress.py'),'--write'],check=True)
