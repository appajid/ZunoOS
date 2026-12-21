from f17_common import *
from f16_common import get
api=runpy.run_path(str(scripts/'check-1314-fresh-apps.py'))
desk=api['qa']['desktop']
class SlowQMP(desk['QMP']):
    def receive(self):
        for attempt in range(5):
            try:return super().receive()
            except TimeoutError:
                if attempt==4:raise
desk['exercise'].__globals__['QMP']=SlowQMP
for label in sys.argv[1:]:
    phase,num=label.split('-')
    need(phase in ('seed','verify','remove') and num.isdigit(),'phase')
    if phase=='seed':
        parent=original_bulk/'amd64/inputs.qcow2'
        frozen(parent,read(original_hd/'amd64/inputs.json')['disk'])
    else:parent=get(disks,logs,{'verify':'seed','remove':'verify'}[phase])
    out=logs/label
    def flow(ui):
        time.sleep(2)
        api['compatibility'](ui,'amd64','7zip',phase)
    print('Starting',label)
    desk['exercise']('amd64','7zip',label,str(parent.with_suffix('')),'reboot',location=(bulk,hd),workflow=flow,expected_slot='B',expected_version='1.3.16',memory_mib=2048,control_root=bulk,screenshot_dir=out,home_shutdown=phase=='remove')
    trace=(out/'boot.log').read_text(errors='replace')
    ordered(trace,['GRUB_SELECT slot=B','HEALTHY slot=B version=1.3.16','LOGIN_ACTIVE','reboot: Power down'])
    need(not re.search('Kernel panic|Oops:|oom-kill:|Out of memory:|EXT4-fs error|SQUASHFS error',trace),'health')
    save(out/'result.json',dict(phase=phase,parent=parent.name,version='1.3.16',slot='B',disk=checkdisk(disks/(label+'.qcow2'),parent)))
    print('PASS',label)
