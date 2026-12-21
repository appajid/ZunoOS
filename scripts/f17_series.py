"""Run F17 on private children in series. Flag any concurrent QEMU job."""
import os
os.environ['F17_SERIAL']='1'
from f17_common import *
import fcntl,datetime
lock=(bulk/'serial.lock').open('a')
fcntl.flock(lock,fcntl.LOCK_EX)
def active():
    rows=subprocess.check_output(['ps','-axo','pid=,ppid=,comm='],text=True)
    return [(int(pid),int(parent)) for row in rows.splitlines() if len(row.split(None,2))==3
            for pid,parent,exe in [row.split(None,2)] if Path(exe).name.startswith('qemu-')]
def now():return datetime.datetime.now().astimezone().isoformat(timespec='seconds')
def run(command):
    job,*args=command.split()
    need(job in ('android','arm','editor','audit','ui','warm','variants','rescue','report'),'unknown task')
    out=hd/('serial-'+'-'.join(command.split())+'.json')
    need(not out.exists(),'new test only')
    while active():time.sleep(3)
    start=now()
    print(start,command,'start',flush=True)
    observed=set()
    samples=0
    overlaps=0
    collisions=[]
    with out.with_suffix('.log').open('x') as log:
        proc=subprocess.Popen([sys.executable,'-Bu',scripts/('f17_'+job+'.py'),*args],stdout=log,stderr=subprocess.STDOUT)
        while proc.poll() is None:
            running=active()
            observed.update(pid for pid,ppid in running if ppid==proc.pid)
            if len(running)>1 or any(ppid!=proc.pid for pid,ppid in running):
                collisions.append([now(),running])
                overlaps+=1
            samples+=1
            time.sleep(1)
    save(out,dict(command=command,start=start,end=now(),status=proc.returncode,pids=sorted(observed),samples=samples,overlaps=overlaps,collisions=collisions))
    print(now(),command,proc.returncode,overlaps,flush=True)
    need(not overlaps,'concurrent QEMU job detected')
    return proc.returncode==0
# Reserve a quiet interval before the new group.
since=time.monotonic()
while time.monotonic()-since<100:
    if active():since=time.monotonic()
    time.sleep(1)
for task in sys.argv[1:]:
    if not run(task):print('REVIEW',task,flush=True)
