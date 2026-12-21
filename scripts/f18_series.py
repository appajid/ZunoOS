"""Matched 4-core QEMU load, user-space host CPU workers only. Never boot a parent."""
from f18_trial import *
import time
trial=completed('late' if idx in ('7','8') else 'fixture',arch)
meta=read(trial/'fixtures.json')
need(meta['index']==ipin and stamp(Path(meta['parent']))==meta['stamp'],'identity')
need(sha(scripts.parent/'config/updates/zuno-update-health.service.d/20-rauc-ready.conf')==meta['dropin'],'tested config')
workdir=scratch/task
folder=workdir/arch
folder.mkdir(parents=True)
logs=out/arch
logs.mkdir()
desk=runpy.run_path(str(scripts/'fresh-apps-ui.py'))
exercise=desk['exercise']
class Four(desk['Guest']):
    def __init__(self,*a,**kw):
        kw['vcpus']=4
        super().__init__(*a,**kw)
    def wait(self,marker,key=None,timeout=360):
        if mode=='hung' and 'ZUNO_M9 HEALTH_FAILED' in marker:
            marker='Z19_STOPPED'
        return super().wait(marker,key,timeout=min(timeout,185))
exercise.__globals__['Guest']=Four
worker="""import time,sys,select
start=time.monotonic()
work=time.process_time()
print('ACTIVE',flush=True)
x=17
while time.monotonic()-start<310 and not select.select([sys.stdin],[],[],0)[0]:
    for _ in range(50000):x=(x*48271)%2147483647
print(time.monotonic()-start,time.process_time()-work)
"""
def flow(ui):
    need(len(ui.q.execute('query-cpus-fast'))==4 and ui.q.execute('query-memory-size-summary')['base-memory']==4294967296,'profile')
    ui.event('SYSTEM_SNAPSHOT valid=1',lambda:ui.q.key('f12'))
    need(('version='+version+' slot='+slot) in ui.guest.wait('\n').decode(),'identity')
    need(version in ui.snap('system'),'visible identity')
    ui.q.key('esc')
    time.sleep(.5)
series={'1':['slow','fixed'],'2':['stock','ready','fixed','slow','slow','fixed','ready','stock'],'3':['fault','hung'],'4':['ready','stock'],'5':['slow','fixed'],'6':['fault','hung'],'7':['late','protected'],'8':['protected','late']}
results=[]
for n,mode in enumerate(series[idx],1):
    label=f'{n}-{mode}'
    src=scratch/trial.name/(mode+'.qcow2')
    fixture=meta['modes'][mode]
    need(stamp(src)==fixture['stamp'],'fixture stamp')
    failure=mode in ('hung','fault','late')
    slot,version=('A','1.3.10') if failure else ('B','1.3.16')
    print(time.strftime('%T'),arch,label,'booting',flush=True)
    jobs=[]
    load=[]
    try:
        for _ in range(3):
            p=subprocess.Popen([sys.executable,'-B','-c',worker],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
            jobs.append(p)
            need(p.stdout.readline().strip()=='ACTIVE','worker')
        exercise(arch,'desktop',label,str(src.with_suffix('')),'reboot',location=(workdir,out),workflow=flow,
           expected_slot=slot,expected_version=version,failed_trial='1.3.16' if failure else None,
           memory_mib=4096,control_root=workdir,screenshot_dir=logs/label,home_shutdown=True)
    finally:
        for p in jobs:
            p.stdin.close()
            p.wait(timeout=15)
            elapsed,cpu=map(float,p.stdout.read().split())
            load.append([elapsed,cpu])
        write(out/(label+'-load.json'),load)
    need(all(t<310 and c/t>.65 for t,c in load),'load not sustained')
    log=logs/label/'boot.log'
    t=log.read_text(errors='replace').replace('\r','')
    def at(name):
        return [float(x) for x in re.findall(r'\[\s*([0-9.]+)\] [^\n]*?'+re.escape(name),t)]
    def first(name):
        v=at(name)
        need(v,'missing telemetry '+name)
        return v[0]
    need(re.findall(r'GRUB_SELECT slot=([AB])',t)==(['B','A'] if failure else ['B']),'boot order')
    need(not re.search('Kernel panic|Oops:|oom-kill:|Out of memory:|EXT4-fs error|SQUASHFS error|File system check failed|fsck exited|I/O error',t),'unexpected failure')
    need(t.count('CONFIRM_MARKED slot=')==1 and 'CONFIRM_MARKED slot='+slot in t and 'LOGIN_ACTIVE' in t and 'reboot: Power down' in t,'health')
    row=dict(mode=mode,case=label,arch=arch,slot=slot,load=load,log_sha256=sha(log),retries=t.count('CONFIRM_RETRY'),delay=fixture['delay'])
    if not failure:
        start,owned,frame,mark,healthy,stop=[first(k) for k in ['Z19_ACTIVATING','Z19_OWNED','ZUNO_M8 FRAME','CONFIRM_MARKED slot=B','HEALTHY slot=B','Z19_STOPPED']]
        row.update(activation=start,owned=owned,frame=frame,mark=mark,healthy=healthy,stop=stop,frame_to_mark=round(mark-frame,4))
        need(owned-start>=fixture['delay']-.1 and mark>frame and healthy>=mark and stop>mark and 'HEALTH_FAILED' not in t,'confirmation order')
        if fixture['fix']:need(not row['retries'] and owned<=mark,'unexpected retry')
        if mode=='slow':need(row['retries']>=1 and 'exit status: 124' in t,'controlled timeout did not reproduce')
    else:
        need('HEALTHY slot=B' not in t and t.count('reboot: Restarting system')==1,'negative control')
        if mode=='fault':need('HEALTH_FAILED slot=B version=1.3.16' in t,'failed desktop')
        if mode=='hung':
            need('Z19_OWNED' not in t and len(at('Z19_ACTIVATING'))==len(at('Z19_STOPPED'))==1 and not row['retries'],'activation interrupted')
            start,stop,reboot=map(first,['Z19_ACTIVATING','Z19_STOPPED','reboot: Restarting system'])
            need(19.5<=stop-start<=27 and stop<reboot<start+fixture['delay'],'readiness bound')
            need(t.index('Z19_STOPPED')<t.index('reboot: Restarting system')<t.index('GRUB_SELECT slot=A'),'restart order')
            row.update(activation=start,stop=stop,reboot=reboot)
    if mode in ('late','protected'):
        b=t.split('GRUB_SELECT slot=A')[0]
        start=first('Z19_SESSION_WAIT')
        frame=first('ZUNO_M8 FRAME')
        activation=first('Z19_ACTIVATING')
        need('ZUNO_M8 FRAME' in b and frame-start>=31.9,'delayed desktop')
        row.update(session=start,frame=frame,activation=activation)
        if mode=='late':
            errors=at('CONFIRM_RETRY')
            need(row['retries']==2 and b.count('exit status: 124')==2 and 'HEALTH_FAILED slot=B version=1.3.16' in b,'late fallback')
            failed=first('HEALTH_FAILED slot=B')
            need(frame<activation<errors[0]<errors[1]<failed,'late order')
            row.update(errors=errors,failed=failed)
        else:need(activation<owned<frame<mark,'readiness before late desktop')
    need(stamp(src)==fixture['stamp'],'parent changed')
    subprocess.run(['qemu-img','check','-q',folder/(label+'.qcow2')],check=True)
    results.append(row)
    write(out/(label+'.json'),row)
    print(time.strftime('%T'),label,'PASS',row['retries'],row.get('frame_to_mark'),flush=True)
write(out/'results.json',results)
