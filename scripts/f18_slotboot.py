"""Exercise the prepared candidate. Inject faults only into separate GRUB children."""
from f18_desktop import *
from f18_vm import assemble
import base64, time,contextlib
def good(stage,cpu):
    jobs=[p.parent for p in out.parent.glob(f'{stage}-{cpu}-*/serial.json')
          if read(p)['status']==0 and not read(p)['collisions'] and read(p)['samples']>0]
    need(len(jobs)==1,'one isolated '+stage+' for '+cpu)
    return jobs[0]
def fixtures(parent,folder):
    controls='[Service]\nStandardOutput=journal+console\nExecStartPre=/usr/bin/echo Z20_BEGIN\nExecStartPre=/usr/bin/sleep 17\nExecStartPost=/usr/bin/echo Z20_READY\nExecStopPost=/usr/bin/echo Z20_STOP\n'
    delay='systemd.set_credential_binary=systemd.unit-dropin.rauc.service:'+base64.b64encode(controls.encode()).decode()
    cmd="""set -eu -o pipefail
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mountpoint -q /dev || mount -t devtmpfs dev /dev
mkdir /run/test
"""
    targets=[]
    for letter,name,option in [('b','delay',delay),('c','mask','systemd.mask=zuno-session.service')]:
        disk=folder/(name+'.qcow2')
        subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',parent,disk],check=True)
        targets.append((disk,'qcow2','z20-'+name))
        cmd+=f"""
test "$(cat /sys/block/vd{letter}/serial)" = z20-{name}
p=$(blkid -t LABEL=ZUNOBOOT -o device /dev/vd{letter}*)
test -b "$p"
mount "$p" /run/test
cd /run/test/grub
grub-editenv grubenv list >/run/current
for item in "ORDER=A B" A_TRY=0 B_TRY=0 A_OK=1 B_OK=1; do grep -Fx "$item" /run/current; done
test "$(grep -c '^linux ' grub.cfg)" = 1
test "$(grep -c 'set rootpart=4$' grub.cfg)" = 1
! grep -Eq 'debug_shell|set_credential|test_lab|systemd.mask' grub.cfg || exit 11
sed -i 's@set rootpart=4$@set rootpart=4\\n  set test_lab="{option}"@;s@ ro rootfstype=@ $test_lab ro rootfstype=@' grub.cfg
grep -Fq 'set test_lab=' grub.cfg
grep -Fq '$test_lab ro rootfstype=' grub.cfg
grub-editenv grubenv list | cmp - /run/current
cd /
sync
umount /run/test
echo FIXTURE_{name}
"""
    t=assemble(cmd,targets,out/'prepare.log')
    for disk,_,_ in targets:
        need('FIXTURE_'+disk.stem in t.splitlines(),'fixture')
        disk.chmod(0o400)
        lineage(disk,parent)
worker="""import time,sys,select
start=time.monotonic()
work=time.process_time()
print('ACTIVE',flush=True)
x=17
while time.monotonic()-start<310 and not select.select([sys.stdin],[],[],0)[0]:
    for _ in range(50000):x=(x*48271)%2147483647
print(time.monotonic()-start,time.process_time()-work)
"""
@contextlib.contextmanager
def pressure(enabled):
    jobs=[]
    sample=[]
    try:
        for _ in range(3 if enabled else 0):
            p=subprocess.Popen([sys.executable,'-B','-c',worker],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
            jobs.append(p)
            need(p.stdout.readline().strip()=='ACTIVE','worker')
        yield sample
    finally:
        for p in jobs:
            p.stdin.close()
            p.wait(timeout=15)
            sample.append(list(map(float,p.stdout.read().split())))
    need(all(t<310 and cpu/t>.65 for t,cpu in sample),'uncontrolled load')
def run(*,installed=False):
    inputs()
    build=good('slotbuild',arch)
    proof=read(build/'verified.json')
    parent=scratch/build.name/'preview.qcow2'
    need(proof['preview']==stamp(parent) and proof['parent_index']==ipin and proof['version']=='1.3.19','input')
    expected_stamp=proof['preview']
    if installed:
        source=good('slotupdate',arch)
        picked=read(source/'verified.json')
        parent=scratch/source.name/arch/'install.qcow2'
        expected_stamp=picked['disk']
        need(stamp(parent)==expected_stamp and picked['B']==proof['B'] and
             picked['record']['root']==picked['A']['prefix_sha256']==proof['A']['prefix_sha256'],'installed image')
        proof['A']=picked['A']
    area=scratch/task
    folder=area/arch
    folder.mkdir(parents=True)
    (out/arch).mkdir()
    fixtures(parent,folder)
    desk=runpy.run_path(str(scripts/'fresh-apps-ui.py'))
    exercise=desk['exercise']
    class Four(desk['Guest']):
        def __init__(self,*a,**kw):
            kw['vcpus']=4
            super().__init__(*a,**kw)
    exercise.__globals__['Guest']=Four
    def flow(ui):
        need(len(ui.q.execute('query-cpus-fast'))==4 and ui.q.execute('query-memory-size-summary')['base-memory']==4294967296,'profile')
        ui.event('SYSTEM_SNAPSHOT valid=1',lambda:ui.q.key('f12'))
        need(('version='+version+' slot='+slot) in ui.guest.wait('\n').decode(),'identity')
        need(version in ui.snap('system'),'visible identity')
        ui.q.key('esc')
        time.sleep(.5)
    rows=[]
    for name,src in [('trial',parent.with_suffix('')),('cold','trial'),('load','delay'),('fallback','mask')]:
        d=out/arch/name
        fail=name=='fallback'
        slot,version=('B','1.3.16') if fail else ('A','1.3.19')
        print(arch,name,'start',flush=True)
        with pressure(name=='load') as samples:
            exercise(arch,'desktop',name,str(src),'reboot',location=(area,out),workflow=flow,expected_slot=slot,expected_version=version,
                failed_trial='1.3.19' if fail else None,memory_mib=4096,control_root=area,screenshot_dir=d,home_shutdown=True)
        log=d/'boot.log'
        t=log.read_text(errors='replace').replace('\r','')
        need(not re.search('Kernel panic|Oops:|oom-kill:|Out of memory:|EXT4-fs error|SQUASHFS error|File system check failed|fsck exited|I/O error|CONFIRM_RETRY|debug_shell',t),'boot failure')
        need(re.findall('GRUB_SELECT slot=([AB])',t)==(['A','B'] if fail else ['A']) and t.count('CONFIRM_MARKED slot=')==1 and
             t.count('HEALTH_FAILED')==int(fail) and t.count('reboot: Restarting system')==int(fail),'boot order')
        if fail:need('HEALTH_FAILED slot=A version=1.3.19' in t and 'HEALTHY slot=A' not in t,'failed trial')
        else:boot(d,slot,version)
        need(version+' | slot '+slot in (d/'system.txt').read_text(),'desktop')
        last=t.split('GRUB_SELECT slot='+slot)[-1]
        def event(k):
            return float(re.search(r'\[\s*([0-9.]+)\] [^\n]*?'+re.escape(k),last).group(1))
        frame,mark,healthy=[event(k) for k in ['ZUNO_M8 FRAME','CONFIRM_MARKED slot='+slot,'HEALTHY slot='+slot+' version='+version]]
        need(frame<mark<=healthy and 'persistent_data=1 root_ro=1 builtin_verified=true' in last and
             'LOGIN_ACTIVE' in last and 'reboot: Power down' in last,'health')
        row=dict(case=name,slot=slot,version=version,workers=samples,frame=frame,mark=mark,healthy=healthy,log=sha(log))
        if name=='load':
            start,ready,stop=map(event,['Z20_BEGIN','Z20_READY','Z20_STOP'])
            need(ready-start>=16.9 and frame<ready<=mark<stop,'delayed readiness')
            row.update(start=start,ready=ready,stop=stop)
        else:need('Z20_' not in t and 'set_credential_binary' not in t,'unexpected control')
        disk=folder/(name+'.qcow2')
        subprocess.run(['qemu-img','check','-q',disk],check=True)
        lineage(disk,folder/(str(src)+'.qcow2'))
        rows.append(row)
        write(d/'observations.json',row)
        print('PASS',arch,name,version,'frame to mark',round(mark-frame,3),flush=True)
    for slot in ('A','B'):
        length=proof['artifacts']['preview.squashfs']['size'] if slot=='A' else read(package/'inventory/source-inventory.json')['architectures'][arch]['root_bytes']
        need(hash_root(folder/'cold.qcow2',area,length,slot)==proof[slot],'post-boot partition '+slot)
    need(stamp(parent)==expected_stamp,'source changed')
    write(out/'verified.json',dict(build=build.name,installed=installed,parent=str(parent),cold=stamp(folder/'cold.qcow2'),arch=arch,boots=rows,root=proof['A']['prefix_sha256']))
if __name__=='__main__':run()
