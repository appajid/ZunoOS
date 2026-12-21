"""Measure all four predeclared cold boots while holding the benchmark lock."""
import argparse
from datetime import datetime, timezone
import fcntl
import json
from pathlib import Path
import runpy
import traceback

def timestamp():
    return datetime.now(timezone.utc).isoformat()

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('profile')
    parser.add_argument('first_trial',type=int)
    args=parser.parse_args()
    bench=runpy.run_path(str(Path(__file__).with_name('test-a4-app-performance.py')))
    out=bench['build']/'a4-notepad-cold-r7'
    trials=list(range(args.first_trial,args.first_trial+4))
    protocol={'host_condition':'User confirmed competing builds paused','declared_utc':timestamp(),
              'profile':args.profile,'trials':trials,'strict_limit_s':82.68,'attempts':[]}
    path=out/f'quiet-series-{args.profile}-{trials[0]}.json'
    with path.open('x') as dest:
        json.dump(protocol,dest,indent=2)
    with (out/'.benchmark.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        for trial in trials:
            attempt={'trial':trial,'started_utc':timestamp()}
            try:
                bench['run']('amd64','notepad',trial,args.profile,7)
                receipt=out/'amd64'/args.profile/f'boot-{trial}'/'receipt.json'
                attempt['seconds']=json.loads(receipt.read_bytes())['measurements']['cold']['click_to_visible_s']
            except Exception as error:
                traceback.print_exc()
                attempt['error']=str(error)
            attempt['finished_utc']=timestamp()
            protocol['attempts'].append(attempt)
            tmp=path.with_suffix('.tmp')
            tmp.write_text(json.dumps(protocol,indent=2)+'\n')
            tmp.replace(path)
            print('SERIES_ATTEMPT',attempt,flush=True)

if __name__=='__main__':
    main()
