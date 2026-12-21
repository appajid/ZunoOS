"""R6 preparation stays separate from the R5 signed-index decision."""
from pathlib import Path
import hashlib, json


def render(base):
    ev=base.parent/'managed-alpha-1319-r6-custody-01'
    source=Path(__file__).with_name('enroll.py')
    if not ev.is_dir() or not source.is_file():
        return [],[]
    def sha(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()
    def read(path):
        return json.loads(path.read_bytes())
    rows=[]
    times=[]
    def add(title,file,when):
        rows.append(f'- [{title}]({file.as_uri()})')
        times.append(when)
    trial=ev/('qualification-'+sha(source)[:12]+'.json')
    if not trial.is_file():
        return [],[]
    q=read(trial)
    before=read(ev/'R5-before.json')
    if (q['production'] or not q['temporary_folder_removed'] or not q['resume'] or q['verified']!=['A','B']
        or len(q['refused'])!=9 or q['kit_source']!=sha(source) or q['physical_arm64']!='pending'
        or before['overlaps'] or before['end']>q['start'] or len(before['files'])!=16):
        raise ValueError('R6 qualification scope')
    add('Disposable enrollment and recovery from both encrypted copies',trial,q['end'])
    for arch,label in [('arm64','ARM64'),('amd64','x86-64')]:
        good=[]
        for s in ev.glob('guest-'+arch+'-*/serial.json'):
            serial=read(s)
            if serial['exit_code'] or serial['collisions'] or not serial['guest_samples']:continue
            result=read(s.parent/'guest.json')
            if (serial['start']<=times[-1] or result['pin']!=q['pin'] or result['request']!=q['request']
                or result['production'] or result['architecture']!=arch or not result['verified']
                or result['channel']!='qualification' or len(set(result['refused']))!=6
                or sha(s.parent/(arch+'.serial.log'))!=result['serial_sha256']):
                raise ValueError('R6 guest evidence')
            good.append((s.parent/'guest.json',serial['end']))
        if not good:break
        if len(good)!=1:raise ValueError('Ambiguous R6 guest checks')
        add(label+' QEMU verified the test enrollment and refused six invalid cases',*good[0])
    final=ev/'handoff.json'
    if len(rows)==3 and final.is_file():
        data=read(final)
        after=read(ev/'R5-after.json')
        if (before['files']!=after['files'] or after['overlaps'] or after['start']<=times[-1]
            or data['production'] or data['physical_arm64']!='pending'
            or sha(ev/'Results.md')!=data['report'] or data['kit']!=sha(Path(data['path'])/'SHA256SUMS')):
            raise ValueError('R6 final receipt')
        add('Offline kit verified and R5 readback unchanged',ev/'Results.md',data['time'])
    return [f'**A3.3 · 1.3.19 R6 offline enrollment preparation · {len(rows)}/4 stages**','',*rows,'',
        'Disposable test keys only. Owner enrollment, two production backup checks and R6 trust integration are pending. Physical ARM64 remains pending. No release approval.',''],times
