"""Two independent disposable children of the signed R3 cold boot. The normal picker uses a third."""
from core06_lab import *
from f18_slotmemprobe import measure_stage
from f18_slotcut import cut_trial
need(signed_r3,'R3')
old=read(good('slotmemprobe',arch)/'verified.json')
stats=measure_stage()
log=logs/'baseline/control.log'
text=trace(log,['INSTALL_WORKER_BEGIN','COPY_COMPLETE','INSTALL_WORKER_COMPLETE','STAGE_COMPLETE inactive_ready=1','STAGE_RESULT 0','MONITOR_DONE'])
need(stats['result']==0 and not stats['killed'] and stats['monitor']==old['monitor']==sha(scripts/'slotmem-monitor.sh')
     and stats['updater']==meta['worker']!=old['updater'] and stats['limits']==['33554432','67108864'],'fixed worker')
data=[list(map(int,l.split()[1:])) for l in text.splitlines() if re.fullmatch(r'MEM( \d+){10}',l)]
peak=max(x[1] for x in data)
total=valid.stat().st_size
need(len(data)==stats['samples']>2 and stats['peak_sample'][1]==peak and
     max(x[0] for x in data)==total==int(re.search(r'COPY_COMPLETE bytes=(\d+)',text)[1])
     and any(0<x[0]<total for x in data),'full copy coverage')
events=list(map(max,zip(*data)))[-3:]
need(events[1:]==[0,0] and peak<67108864,'worker limit or kill')
write(out/'worker.json',stats)
print('PASS',arch,'staging peak bytes',peak,'events high/max/kill',events)
partial=cut_trial()
need(partial['recovered_A']==source_receipt['initial_A'] and partial['notes']==source_receipt['notes']
     and partial['manifest']==manifest and stamp(seed)==before,'interrupted recovery')
write(out/'interruption.json',partial)
finish(parent=clean.name,binding=packet['binding'],bundle=packet['bundle'],peak=peak,samples=len(data),
       max_events=events[1],high_events=events[0],kills=events[2],limits=stats['limits'],monitor=sha(out/'worker.json'),
       cut=sha(out/'interruption.json'),A=partial['recovered_A'],notes=partial['notes'],disk=partial['disk'])
print('PASS',arch,'interrupted write, retained A and both notes')
