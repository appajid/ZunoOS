"""Measure four launches with three CPU workers, then verify the ARM64 note."""
from contextlib import ExitStack
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import runpy
import select
import shutil
import tempfile
import subprocess
import sys
import time
import traceback

from qemu_cold_host_sample import sample

SCRIPTS=Path(__file__).resolve().parent
PROFILE='lz4-compact-cache-desktop-io'

def utc():
    return datetime.now(timezone.utc).isoformat()

def worker():
    import hashlib
    block=bytes(256*1024)
    # The parent owns the only writer. EOF stops the worker even on parent exit.
    while not select.select([sys.stdin],[],[],0)[0]:
        for _ in range(100):
            hashlib.sha256(block).digest()

def stage_disks(directory,out,bench,tag):
    source=Path('/Volumes/Seagate/ZunoOS-a4-notepad-cold-r8/amd64/lz4-compact-cache-desktop-io/boot-2.qcow2')
    if tag in ('madvise','qos'):
        # Match the original loaded control before the larger Settings/phone/IME cache.
        reference=bench['build']/'a4-notepad-cold-r8/amd64/lz4-compact-cache-desktop-io/boot-2/receipt.json'
        source=Path(json.loads(reference.read_bytes())['parent'])
    original_pack=bench['build']/'android-cold-launch-r8/amd64/cold-r17/android.squashfs'
    base=directory/'signed-slot-b.qcow2'
    pack=directory/'android.squashfs'
    # Preserve the original encrypted filesystem's logical bytes, including unallocated sectors.
    subprocess.run(['qemu-img','convert','-f','qcow2','-O','qcow2',str(source),str(base)],check=True)
    base.chmod(0o400)
    subprocess.run(['qemu-img','compare','-q','-f','qcow2','-F','qcow2',str(source),str(base)],check=True)
    chain=json.loads(subprocess.check_output(['qemu-img','info','--backing-chain','--output=json',str(source)]))
    flat=json.loads(subprocess.check_output(['qemu-img','info','--backing-chain','--output=json',str(base)]))
    assert len(flat)==1 and flat[0]['virtual-size']==chain[0]['virtual-size']
    shutil.copyfile(original_pack,pack)
    pack.chmod(0o400)
    sha=bench['desktop']['sha']
    digest=sha(pack)
    assert digest=='bc2d671778b95de96410bdb89cc7111d09099816731aeec8f6706d3b39fb2866'
    proof=dict(directory=str(directory),source=str(source),qemu_img_compare='identical',
               source_layers=len(chain),flat_layers=len(flat),bytes=base.stat().st_size,
               flat_sha256=sha(base),pack_sha256=digest,pack_bytes=pack.stat().st_size)
    (out/f'{tag}-stage.json').write_text(json.dumps(proof,indent=2)+'\n')

def main(series,ssd,madvise,qos=False):
    if madvise and qos:
        raise ValueError('Select one SSD experiment')
    tag='qos' if qos else 'madvise' if madvise else 'ssd'
    ssd=ssd or madvise or qos
    bench=runpy.run_path(str(SCRIPTS/'test-a4-app-performance.py'))
    profile='lz4-compact-cache-desktop-prepared-io' if series==9 else PROFILE
    if ssd:
        assert series==9
        profile=f'lz4-compact-cache-desktop-ssd-{tag}-io' if madvise or qos else 'lz4-compact-cache-desktop-prepared-ssd-io'
    out=bench['build']/f'a4-notepad-cold-r{series}'
    assert out.parent==Path('/Volumes/Macintosh HD2/ZunoOS/build') and os.path.ismount('/Volumes/Seagate')
    out.mkdir(exist_ok=True)
    protocol=dict(profile=profile,trials=[1,2,3,4],declared_utc=utc(),strict_limit_s=82.68,
                  workers=3,minimum_interval_cpu_cores=2.4,warmup_s=30,interval_evaluation_min_s=1,
                  workload='Three normal-priority SHA-256 loops with a 256 KiB input per worker',
                  logical_cpus=os.cpu_count(),attempts=[])
    if series==10:
        protocol.update(trials=list(range(1,9)),stop_after_consecutive=4,
                        reference='a4-notepad-cold-r8',attempts_limit=8)
    if series==11:
        candidate='lz4-compact-cache-desktop-heap32-io'
        protocol.update(trials=list(range(1,7)),profiles=[PROFILE]+[candidate]*4+[PROFILE],
                        candidate_trials=[2,3,4,5],reference='a4-notepad-cold-r10')
    path=out/(f'loaded-series-{tag}.json' if ssd else 'loaded-series.json')
    with path.open('x') as f:
        json.dump(protocol,f,indent=2)
    def save():
        tmp=path.with_suffix('.tmp')
        tmp.write_text(json.dumps(protocol,indent=2)+'\n')
        tmp.replace(path)
    with ExitStack() as stack:
        stage=None
        if ssd:
            stage=Path(stack.enter_context(tempfile.TemporaryDirectory(prefix='zuno-r9-ssd-',dir='/private/tmp')))
            stage_disks(stage,out,bench,tag)
        workers=[]
        for _ in range(protocol['workers']):
            p=stack.enter_context(subprocess.Popen([sys.executable,__file__,'--worker'],stdin=subprocess.PIPE))
            stack.callback(p.stdin.close)
            workers.append(p)
        protocol['pids']=[p.pid for p in workers]
        def load_sample():
            cpu=[]
            for p in workers:
                if p.poll() is not None:
                    raise RuntimeError('Background worker exited')
                cpu.append(sample(p.pid,0)['qemu_cpu_s'])
            return dict(load_monotonic_s=time.monotonic(),worker_cpu_s=cpu)
        protocol['before_warmup']=load_sample()
        time.sleep(protocol['warmup_s'])
        protocol['after_warmup']=load_sample()
        save()
        streak=0
        for trial in protocol['trials']:
            if series==11:
                profile=protocol['profiles'][trial-1]
            attempt=dict(trial=trial,started_utc=utc(),load_before_boot=load_sample())
            if series==11:
                attempt['profile']=profile
            try:
                bench['run']('amd64','notepad',trial,profile,series,load_sample,stage)
                receipt=out/'amd64'/profile/f'boot-{trial}'/'receipt.json'
                attempt['seconds']=json.loads(receipt.read_bytes())['measurements']['cold']['click_to_visible_s']
            except Exception as error:
                traceback.print_exc()
                attempt['error']=repr(error)
            attempt.update(finished_utc=utc(),load_after_boot=load_sample())
            if series==10 and 'seconds' in attempt:
                from notepad_load_gate import delivered_load
                samples=json.loads((receipt.parent/'host-samples.json').read_bytes())
                load=delivered_load(protocol,attempt,samples)
                attempt['minimum_delivered_cores']=load['minimum']
                streak=streak+1 if attempt['seconds']<protocol['strict_limit_s'] and load['verified'] else 0
            else:
                streak=0
            protocol['attempts'].append(attempt)
            save()
            print('LOAD_TRIAL',trial,attempt.get('seconds'),attempt.get('error',''),flush=True)
            if series==10 and streak==protocol['stop_after_consecutive']:
                break
    protocol['workers_exit_codes']=[p.returncode for p in workers]
    protocol['load_stopped_utc']=utc()
    save()
    if not ssd or not (out/'arm64/standard/boot-1/receipt.json').is_file():
        bench['run']('arm64','notepad',1,'standard',series)

if __name__=='__main__':
    if sys.argv[1:]==['--worker']:
        worker()
    else:
        import argparse
        parser=argparse.ArgumentParser(description=__doc__)
        parser.add_argument('--series',type=int,choices=(8,9,10,11),default=8)
        parser.add_argument('--ssd',action='store_true')
        parser.add_argument('--madvise',action='store_true')
        parser.add_argument('--qos',action='store_true')
        args=parser.parse_args()
        main(args.series,args.ssd,args.madvise,args.qos)
