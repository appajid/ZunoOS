"""One separate loaded control boot for detail on the two Android readiness markers."""
from contextlib import ExitStack
import json
from pathlib import Path
import re
import runpy
import subprocess
import sys
import time

from notepad_load_gate import delivered_load
from qemu_cold_host_sample import sample

scripts=Path(__file__).resolve().parent
bench=runpy.run_path(str(scripts/'test-a4-app-performance.py'))
report=runpy.run_path(str(scripts/'report-a4-art-heap.py'))
out=report['build']/'a4-notepad-cold-r11'
profile=report['control']


def main():
    # Keep this diagnostic and its receipts separate from the six performance tests.
    plan=report['read'](out/'loaded-series.json')
    trace=out/'service-trace'
    trace.mkdir(exist_ok=False)
    with ExitStack() as stack:
        workers=[]
        for _ in range(plan['workers']):
            worker=stack.enter_context(subprocess.Popen([sys.executable,str(scripts/'run-a4-loaded-host.py'),'--worker'],stdin=subprocess.PIPE))
            stack.callback(worker.stdin.close)
            workers.append(worker)
        def cpu():
            assert all(w.poll() is None for w in workers)
            return dict(load_monotonic_s=time.monotonic(),
                        worker_cpu_s=[sample(w.pid,0)['qemu_cpu_s'] for w in workers])
        plan['before_warmup']=cpu()
        time.sleep(plan['warmup_s'])
        plan['after_warmup']=cpu()
        attempt=dict(load_before_boot=cpu())
        bench['run']('amd64','notepad',7,profile,11,cpu,trace_services=True)
        attempt['load_after_boot']=cpu()
    assert all(w.returncode==0 for w in workers)
    folder=trace/'amd64'/profile/'boot-7'
    load=delivered_load(plan,attempt,report['read'](folder/'host-samples.json'))
    proof=report['read'](out/'verified-results.json')['verified_runs']['amd64/'+profile+'/boot-1']
    original=report['audit']['baseline']
    old=report['read'](original/'verified-results.json')
    anchor=next(r for r in old['runs'] if r['architecture']=='amd64' and r['profile']==old['candidate'])
    path=original/anchor['folder']/'receipt.json'
    assert report['sha'](path)==anchor['receipt_sha256']
    baseline=report['read'](path)
    verifier=report['audit']['audit']
    row=verifier['verify_run'](folder/'receipt.json',proof['root_sha256'],proof['cms_sha256'],baseline,proof['note'],proof['pack_sha256'],out)
    points=report['boot_phases'](folder)['points']
    start,end=points['package_ready'],points['activity_ready']
    durations=[]
    path=folder/'system-server-timings.txt'
    for line in path.read_text().splitlines():
        hit=re.match(r'^\s*([\d.]+)\s+(\d+)\s+(\d+)\s+\w\s+(SystemServerTiming(?:Async)?): (.*?) took to complete: (\d+)ms',line)
        if not hit: continue
        finish=float(hit[1])
        length=int(hit[6])/1000
        overlap=min(end,finish)-max(start,finish-length)
        if overlap>0:
            durations.append(dict(name=hit[5],tag=hit[4],main_thread=hit[2]==hit[3],duration_s=length,
                                  overlap_s=round(overlap,3),wholly_inside=finish<=end and finish-length>=start))
    durations.sort(key=lambda d:d['overlap_s'],reverse=True)
    summary=dict(note=row['note'],boot_id=row['boot'],load=load,receipt_sha256=row['receipt_sha256'],
                 trace_sha256=report['sha'](path),package_ready=start,activity_ready=end,spans=durations)
    (trace/'verified-trace.json').write_text(json.dumps(summary,indent=2)+'\n')
    lines=[f'Package manager ready to activity manager ready: {end-start:.3f} guest seconds.',
           f'Captured {len(durations)} timed spans of at least 10 ms overlapping the interval. Timings can nest or run on different threads. Do not add their durations.',
           'Largest spans on the main thread entirely inside the interval:']
    inside=[d for d in durations if d['main_thread'] and d['wholly_inside']]
    lines += [f"{d['name']}: {d['duration_s']:.3f} s" for d in inside[:5]]
    if not inside: lines.append('No complete main-thread span available in the retained log.')
    (trace/'findings.txt').write_text('\n'.join(lines)+'\n')
    print('\n'.join(lines))

if __name__=='__main__':
    main()
