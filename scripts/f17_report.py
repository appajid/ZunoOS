"""Make a scoped release decision from completed local runs. Always preserve failures."""
from f17_common import *
from f17_check_log import classify,validate
from f17_admission import assess
from f17_variants import serial
import datetime
serial()
name=sys.argv[1]
need(re.fullmatch(r'review-\d+',name),'review id')
out=hd/name
out.mkdir()
index=read(original_hd/'amd64/inputs.json')['index']
need(index=='fc3d1bce280036657f1ba85117dfbefb5cee741a9e9ff5ae07acf03654b88a98','candidate')
prev=read(original_hd/'inventory.json')
need(prev['total']==2311,'manifest verification')
runs=sorted((read(f) for f in hd.glob('serial-*.json')),key=lambda r:r['start'])
for a,b in zip(runs,runs[1:]):
    need(a['end']<=b['start'],'interleaved tasks')
excluded=[r for r in runs if r['overlaps']]
# Exclude every collided job regardless of process origin. Do not credit any child of an excluded fixture.
accepted=[r for r in runs if r['status']==0 and r['overlaps']==0]
repeat=any(r['command'].startswith('audit amd64 zip ') for r in accepted)
save(out/'execution.json',dict(policy='single queue including hashing, builder, inspector and QEMU, sampled at approximately one-second intervals',runs=runs,excluded_overlaps=excluded,isolated_successes=accepted,zip_repeat_passed=repeat,excluded='All initial f17-r1 runs are context only. The isolated queue has its own results.',failures=[r['command'] for r in runs if r['status']]))
warnings={}
for folder in [original_hd,hd]:
    for log in folder.glob('*/*/*.log'):
        if log.name in ('rescue.log','boot.log','inspection.log'):
            row=classify(log.read_text(errors='replace'))
            if row:warnings[str(log)]=dict(row,sha256=sha(log))
warning=original_hd/'amd64/prepare.log'
warnings[str(warning)]=dict(classify(warning.read_text(errors='replace')),sha256=sha(warning))
save(out/'original-warnings.json',warnings)
timings={}
variants={}
for arch in ('amd64','arm64'):
    path=hd/arch
    fixture=path/'fixture-1'
    check=read(fixture/'filesystem.json')
    log=fixture/'independent-fsck.log'
    validate(log.read_text(errors='replace'))
    need(check['log']==sha(log) and check['logged_source'],'missing source')
    timings[arch]={}
    for p in path.glob('*/boot.log'):
        if not p.parent.name.startswith(('warm-','baseline-','androidkeep-')):continue
        trace=p.read_text(errors='replace')
        def stamp(token):return float(re.search(r'\[\s*([0-9.]+)\] [^\n]*?'+token,trace).group(1))
        frame=stamp('ZUNO_M8 FRAME')
        mark=stamp('CONFIRM_MARKED')
        timings[arch][p.parent.name]=dict(frame=frame,confirmation=mark,after_frame=round(mark-frame,3),healthy=stamp('HEALTHY slot=B'),clean='reboot: Power down' in trace,retries=trace.count('CONFIRM_RETRY'))
    variants[arch]={}
    for result in path.glob('variants-*/*/verified.json'):
        v=read(result)
        need(sha(result.parent/'boot.log')==v['trace'] and not v['release'],'boot evidence')
        build=result.parent.parent.name.split('-')[1]
        case=result.parent.name.split('-')[1]
        if any(r['command']==f'variants {arch} {build}' for r in accepted) and any(r['command'].split()[:4]==['rescue',arch,build,case] for r in accepted):
            variants[arch][v['mode']]=str(result.relative_to(hd))
save(out/'boot-comparison.json',timings)
save(out/'variant-evidence.json',variants)
assess(out,index,save)
tests=subprocess.run([sys.executable,'-B','-m','unittest','-v','test_f17_check_log','test_release_readiness'],cwd=scripts,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
(out/'guard-tests.txt').write_bytes(tests.stdout)
tests.check_returncode()
print('Validated',len(runs),'timed steps;',len(warnings),'warnings retained;',variants)
