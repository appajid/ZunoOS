"""On a separate branch, fail the staged slot and verify recovery and a new cold boot."""
from f16_common import *
mode=sys.argv[1]
disks,logs=paths(mode)
def invoke(name,*args):
    sys.argv=[str(scripts/('f16_'+name+'.py')),mode,*args]
    runpy.run_path(sys.argv[0],run_name='__main__')
    rescue_hash(rescue)
# A direct boot of the staged disk with no fault and no serial test fixture.
jobs=['trial','fallback','clean','cold']
if mode=='signed':jobs.append('normal')
for job in jobs:
    if list(logs.glob(job+'-*/result.json')):
        get(disks,logs,job)
        continue
    if job in ('trial','clean'):invoke('fault',job)
    else:
        trial=1
        while (logs/(job+'-'+str(trial))).exists():trial+=1
        invoke('boot',job+'-'+str(trial))
