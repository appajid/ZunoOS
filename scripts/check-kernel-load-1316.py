"""Audit measurements, interval coverage and negative controls independently of the guest runner."""
import re,runpy,sys
from pathlib import Path
scripts=Path(__file__).resolve().parent
aux=runpy.run_path(str(scripts/'audit-kernel-load-1316.py'))
load,st,arch,out,require,read,signed,note,ui=(aux[k] for k in ('load','st','arch','out','require','read','signed','note','ui'))
fault=re.compile(r'Kernel panic|Oops:|\] BUG:|WARNING: CPU|HEALTH_FAILED|startup deadline reached|'
    r'did not finish starting Settings|watchdog:.*lockup|out of memory|oom-kill|reboot: Restarting system|'
    r'general protection fault|Unable to handle kernel|rcu:.*stall|blocked for more than|'
    r'ZUNO_APK_(INSTALL_UNCONFIRMED|VERIFY_FAILED)|I/O error|EXT4-fs (error|warning)|'
    r'BUG: soft lockup|hung_task:|STEP_RC=[1-9]|Buffer I/O|page allocation failure|'
    r'uncorrectable error|blk_update_request:|end_request: I/O|task .* blocked for more than',re.I)

def check_load(trace,start,launched):
    require(not fault.search(trace),'Kernel, application or I/O fault')
    require(trace.count('SOAK_COMPLETE')==1 and 'load.sh: OK' in trace,'Workload completion')
    # The pre-login progress check prints the first pass and one sample.
    block=trace[trace.index('ZUNO_APK_LAUNCHED'):trace.index('SOAK_COMPLETE')]
    rows=[(float(t),*map(int,args)) for t,*args in re.findall(r'LOAD ([0-9.]+) (\d+) (\d+) (\d+) (\d+) (\d+) (\d+)',block)]
    passes=[(float(t),int(n)) for t,n in re.findall(r'PASS_IO ([0-9.]+) (\d+)',block)]
    require(len(rows)==int(re.search(r'(\d+)\s+samples\b',block)[1]) and
            len(passes)==int(re.search(r'(\d+)\s+passes\b',block)[1]),'Serial capture counts')
    require([n for t,n in passes]==list(range(1,len(passes)+1)),'I/O pass continuity')
    require(len(rows)>40 and rows[0][1]==rows[-1][1]==0 and all(r[4]==0 for r in rows),'Baseline, cleanup or OOM')
    active=rows[1:-1]
    lo,hi=active[0],active[-1]
    require(lo[0]<=passes[0][0]<start<launched<=hi[0] and hi[0]-lo[0]>=420,'Loaded launch interval')
    require(all(r[1]>=512 and r[2]>0 for r in active),'Held pages')
    require(all(b[0]>a[0] and all(b[i]>=a[i] for i in (3,5,6)) for a,b in zip(rows,rows[1:])),'Counter order')
    timeline=[lo[0]]+[t for t,n in passes]+[hi[0]]
    gaps=[b-a for a,b in zip(timeline,timeline[1:])]
    require(min(gaps)>=0 and max(gaps)<60,'Gap in disk activity')
    require(max(b[0]-a[0] for a,b in zip(active,active[1:]))<30,'Gap in memory samples')
    reads,writes=[(hi[i]-lo[i])/2048 for i in (5,6)]
    require(reads>=16*len(passes) and writes>=2*len(passes),'Guest disk counters')
    minutes=[]
    for i in range(int((hi[0]-lo[0])//60)):
        bound=lo[0]+60*i
        span=[r for r in active if bound<=r[0]<bound+60]
        count=sum(bound<=t<bound+60 for t,n in passes)
        require(count>0 and len(span)>=3,'Minute coverage')
        minutes.append(dict(minute=i+1,io_cycles=count,pgscan_delta=span[-1][3]-span[0][3],
                    min_held_mib=min(r[1] for r in span),max_available_mib=round(max(r[2] for r in span)/1024,1)))
    require(hi[3]>lo[3],'No kernel page reclaim observed')
    return dict(seconds=round(hi[0]-lo[0],2),samples=len(active),start_s=lo[0],end_s=hi[0],
        baseline_available_mib=round(rows[0][2]/1024,1),released_available_mib=round(rows[-1][2]/1024,1),
        held_mib=[f(r[1] for r in active) for f in (min,max)],
        available_mib=[round(f(r[2] for r in active)/1024,1) for f in (min,max)],
        pages_scanned=hi[3]-lo[3],oom_kills=hi[4]-lo[4],io_passes=len(passes),
        vda_read_mib=round(reads,2),vda_written_mib=round(writes,2),verified_mib=2*len(passes),
        longest_io_gap_s=round(max(gaps),2),minutes=minutes)

def validate(label):
    path=out/label
    log=path/'boot.log'
    text=log.read_text(errors='replace')
    fresh=label!='cold'
    require(not fault.search(text),'Log failure '+label)
    profile=read(path/'qemu-profile.json')
    require(profile['arch']=='amd64' and profile['accel']=='tcg' and profile['vcpus']==4 and profile['memory_mib']==4096,'Profile')
    require(all(text.count(k)==1 for k in ('GRUB_SELECT slot=B','CONFIRM_MARKED slot=B','ZUNO_ANDROID_TABLET',
            'ZUNO_APK_LAUNCHED','ZUNO_GUIDED APK_ICON','reboot: Power down')),'Boot markers')
    require(all(text.count(k)==int(fresh) for k in ('ZUNO_APK_INSTALL_REQUEST','ZUNO_APK_INSTALL_RETURN rc=0','ZUNO_APK_INSTALLED')),
            'Single install')
    timing=st['check']['fresh']['check_boot'](log,arch,fresh,'1.3.16')
    result=dict(profile=profile,timing=timing)
    if fresh:
        start,launched=[float(re.search(r'\[\s*([0-9.]+)\][^\n]*'+k,text)[1])
                        for k in ('ZUNO_APK_START task=install','ZUNO_APK_LAUNCHED')]
        result['load']=check_load(text,start,launched)
        for stem in ('typed','saved','after-load'):
            require(note in ' '.join((path/(stem+'.txt')).read_text().lower().split()),stem)
        require(any(ui['has'](path/'after-load.png',note,ui[k]) for k in ('row','pane')),'Check note region')
    else:
        require('debug-shell.service' not in text and 'SOAK_COMPLETE' not in text,'Normal reboot')
        ui['check_opened'](path,note)
    return result

if __name__=='__main__':
    for label in sys.argv[1:]:
        print(label,validate(label))
