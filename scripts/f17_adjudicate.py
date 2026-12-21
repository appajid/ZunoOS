"""Adjudicate frozen F17 logs. No VM or disk image access. Run from the source tree."""
import hashlib
import json
from pathlib import Path
import sys

def check(ok, why):
    if not ok:
        raise ValueError(why)

def sha(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()

def read(file):
    return json.loads(file.read_text())

def trace(file):
    return file.read_text(errors='replace').replace('\r', '')

def verify(root, review):
    jobs = sorted((read(f) for f in root.glob('serial-*.json')), key=lambda r: r['start'])
    for a,b in zip(jobs,jobs[1:]):
        check(a['end'] <= b['start'], 'queue overlap')
    ok = {r['command'] for r in jobs if not r['status'] and not r['overlaps'] and r['samples']}
    check('report '+review in ok, 'unverified review')
    manifest = read(root/review/'variant-evidence.json')
    warning = 'Warning: File system check failed but did not detect errors'
    guard = sha(Path('config/installer/rescue-root-check.sh'))
    builder = sha(Path('scripts/f17_fs_build.sh'))
    expected = {'good':'verified','missing':'checker-unavailable status=127',
                'damaged':'warning status=0','incomplete':'incomplete status=1',
                'status4':'checker status=4','status8':'checker status=8'}
    results = {}
    for arch in ('amd64','arm64'):
        data = root/arch
        cases = manifest[arch]
        check(set(cases)==set(expected), 'case coverage')
        base = (root/cases['good']).parents[1]
        build = read(base/'result.json')
        check(base.parent==data and build['release'] is False, 'scope')
        check(guard==build['guard'] and builder==build['builder'], 'source mismatch')
        check(build['sha256']==read(data/'fixture-1/filesystem.json')['sha256'], 'parent mismatch')
        run = base.name.split('-')[1]
        check(f'variants {arch} {run}' in ok, 'builder not isolated')
        check(f'rescue {arch} {run} 1 good damaged missing incomplete status8 status4' in ok, 'boot run not isolated')
        for case, reason in expected.items():
            record = root/cases[case]
            item = read(record)
            log = record.with_name('boot.log')
            check(record.parent==base/(case+'-1') and sha(log)==item['trace'], 'trace mismatch')
            check(item['mode']==case and item['arch']==arch and item['expected']==reason and item['release'] is False, 'case mismatch')
            t = trace(log)
            check('ZunoOS independent rescue' in t and 'reboot: Power down' in t and warning not in t, 'wrong boot')
            if case=='good':
                check(t.count('ZUNO_RESCUE_FS VERIFIED')==1 and 'REFUSED' not in t and
                      'ZUNO_RESCUE_READY arch='+arch in t and 'F17_RESCUE_CONSOLE_VERIFIED\nSTEP_RC=0' in t, 'console')
            else:
                check('ZUNO_RESCUE_FS REFUSED reason='+reason in t, 'refusal')
                check(not any(s in t for s in ['ZUNO_RESCUE_READY','ZUNO_RESCUE#','ZUNO_RESCUE_FS VERIFIED','Running /scripts/local-bottom']), 'unsafe continuation')
                if case=='damaged':
                    check('Free inodes count wrong' in t and 'F17_DAMAGE_RC=0' in trace(base/'build.log'), 'damage')
                if case=='incomplete':
                    check('Pass 1:' in t and 'Pass 2:' not in t, 'fault injection')
        controls = []
        for log in sorted(data.glob('baseline-*/boot.log')):
            label = log.parent.name
            t = trace(log)
            check('ZUNO_RESCUE_FS' not in t and warning not in t, 'rescue path in regular boot')
            phase = 'warm '+arch+' baseline '+label.split('-')[1]
            if phase in ok:
                check(all(s in t for s in ['HEALTHY slot=B version=1.3.16','LOGIN_ACTIVE','reboot: Power down']), 'control missing')
                check('CONFIRM_RETRY' not in t and 'HEALTH_FAILED' not in t, 'control retry')
                controls.append(label)
        check(controls,'no clean control')
        results[arch] = dict(variant=base.name, parent=build['sha256'], cases=expected, clean_controls=controls)
    return dict(release=False,guard=guard,architectures=results,excluded=[j['command'] for j in jobs if j['overlaps']])

if __name__=='__main__':
    print(json.dumps(verify(Path(sys.argv[1]),sys.argv[2]),indent=2))

