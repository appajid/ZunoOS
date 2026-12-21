"""Measure the shipping A installer, including rejected and interrupted attempts."""
from core06_lab import *
monitor=scripts/'slotmem-monitor.sh'
fixture(monitor,'measure.sh',sha(monitor))
def probe(g):
    note_check(g)
    check(g,'sh /state/inbox/measure.sh',1500)
    note_check(g)
def measure_stage(parent=None):
    disk=controlled('baseline',parent=parent,audit_only=probe)
    log=logs/'baseline/control.log'
    raw=log.read_text(errors='replace').replace('\r','')
    need('MONITOR_DONE' in raw and 'INSTALL_WORKER_BEGIN' in raw and 'reboot: Power down' in raw,'instrumentation')
    limit=re.search(r'LIMITS (\S+) (\S+)',raw)
    samples=[list(map(int,l.split()[1:])) for l in raw.splitlines() if re.fullmatch(r'MEM( \d+){10}',l)]
    need(samples and limit,'memory sampling')
    result=int(re.search(r'STAGE_RESULT (\d+)',raw)[1])
    killed='Killed process' in raw and '(zuno-update)' in raw
    if result:
        need(killed and 'FAILURE_STATE_VERIFIED' in raw and 'INSTALL_WORKER_COMPLETE' not in raw,'unexpected stage failure')
    else:
        need(not killed and 'ZUNO_TRUST VERIFIED manifest_sha256='+manifest+' payload_verity=1' in raw and 'INSTALL_WORKER_COMPLETE verified_exit=0' in raw,'successful update')
    for name in notes:need(raw.count('/state/zuno-user/'+name+': OK')==2,'note retention')
    return dict(**packet,arch=arch,trace=sha(log),monitor=sha(monitor),limits=list(limit.groups()),
        peak_sample=max(samples,key=lambda x:x[1]),samples=len(samples),result=result,killed=killed,
        updater=re.search(r'([0-9a-f]{64})  /usr/lib/zunoos/zuno-update',raw)[1],notes=salvage['hashes'])

if __name__=='__main__':
    value=measure_stage()
    write(out/'verified.json',value)
    print('Measured stock updater',arch,value['result'],value['limits'],value['peak_sample'])
