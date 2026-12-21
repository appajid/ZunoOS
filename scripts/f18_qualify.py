"""Install and cold boot the actual service drop-in on a disposable, unsigned preview."""
from f18_trial import *
from f18_vm import assemble
import base64,time
inv,assets=inputs()
prep=completed('picker',arch)
before=read(prep/'verified.json')
src=root/prep.name/arch/'first-update.qcow2'
need(before['confirmed_B']['prefix_sha256']==inv[arch]['root_sha256'] and before['index']==ipin,'signed ancestor')
need(src.resolve()==src and not src.stat().st_mode&0o222,'read-only source')
parent=stamp(src)
area=scratch/task
folder=area/arch
folder.mkdir(parents=True)
disk=folder/'engineering.qcow2'
subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',src,disk],check=True)
config=scripts.parent/'config/updates'
drop=config/'zuno-update-health.service.d/20-rauc-ready.conf'
need(sha(drop)==read(completed('fixture',arch)/'fixtures.json')['dropin'],'same fix')
cmd=(scripts/'f19-preview.sh').read_text()
for key,value in dict(AROOT=before['initial_A']['partition_sha256'],BROOT=before['confirmed_B']['partition_sha256'],
    DIGEST=sha(drop),SCRIPT=base64.b64encode((config/'install-confirmation.sh').read_bytes()).decode(),
    CONFIG=base64.b64encode(drop.read_bytes()).decode()).items():
    cmd=cmd.replace('@'+key+'@',value)
log=assemble(cmd,[(disk,'qcow2','z19-preview')],out/'assembly.log')
need('PREVIEW_DISK_VERIFIED' in log and parent==stamp(src),'assembly')
disk.chmod(0o400)
size=int(re.search('PREVIEW_BYTES=(\\d+)',log).group(1))
hash0=re.search('([0-9a-f]{64})  preview.sq',log).group(1)
print(arch,'engineering root',size,hash0,'delta',size-inv[arch]['root_bytes'])
desk=runpy.run_path(str(scripts/'fresh-apps-ui.py'))
exercise=desk['exercise']
class Four(desk['Guest']):
    def __init__(self,*a,**kw):
        kw['vcpus']=4
        super().__init__(*a,**kw)
exercise.__globals__['Guest']=Four
(out/arch).mkdir()
def flow(ui):
    need(len(ui.q.execute('query-cpus-fast'))==4 and ui.q.execute('query-memory-size-summary')['base-memory']==4294967296,'profile')
    ui.event('SYSTEM_SNAPSHOT valid=1',lambda:ui.q.key('f12'))
    need('version=1.3.16 slot=B' in ui.guest.wait('\n').decode(),'identity')
    need('1.3.16' in ui.snap('system'),'visible identity')
    ui.q.key('esc')
    time.sleep(.5)
rows=[]
for name,base_disk in [('trial','engineering'),('cold','trial')]:
    d=out/arch/name
    exercise(arch,'desktop',name,base_disk,'reboot',location=(area,out),workflow=flow,expected_slot='B',expected_version='1.3.16',
        memory_mib=4096,control_root=area,screenshot_dir=d,home_shutdown=True)
    t=trace(d/'boot.log',['GRUB_SELECT slot=B','ZUNO_M8 FRAME','CONFIRM_MARKED slot=B','HEALTHY slot=B version=1.3.16','LOGIN_ACTIVE','reboot: Power down'])
    need('CONFIRM_RETRY' not in t and 'Z19_' not in t and t.count('GRUB_SELECT slot=')==1 and t.count('CONFIRM_MARKED')==1 and '1.3.16 | slot B' in (d/'system.txt').read_text(),'preview')
    child=folder/(name+'.qcow2')
    subprocess.run(['qemu-img','check','-q',child],check=True)
    rows.append(dict(case=name,log=sha(d/'boot.log'),disk=str(child)))
    print('PASS',arch,name,flush=True)
need(parent==stamp(src),'unchanged parent')
write(out/'verified.json',dict(signed=False,arch=arch,parent_index=ipin,parent=str(src),patch=sha(drop),root=hash0,
         size=size,original_size=inv[arch]['root_bytes'],boots=rows))
