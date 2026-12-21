"""Unmodified signed desktop control. New private snapshot for each run."""
from f18_common import *
f17=base/'f17-isolated-r1'
known=read(f17/arch/'androidkeep-1/result.json')
src=Path(known['parent'])
need(src.is_file() and src.resolve()==src and not src.stat().st_mode&0o222 and sha(src)==known['digest'],'desktop parent')
parent=stamp(src)
work=scratch/task
(work/arch).mkdir(parents=True)
(out/arch).mkdir()
label='desktop'
logdir=out/arch/label
desk=runpy.run_path(str(scripts/'fresh-apps-ui.py'))
def flow(ui):
    need(len(ui.q.execute('query-cpus-fast'))==4 and ui.q.execute('query-memory-size-summary')['base-memory']==4*1024**3,'profile')
    ui.snap('desktop')
desk['exercise'](arch,'notepad',label,str(src.with_suffix('')),'reboot',location=(work,out),workflow=flow,
    expected_slot='B',expected_version='1.3.16',control_root=work,screenshot_dir=logdir,home_shutdown=True)
log=logdir/'boot.log'
t=log.read_text(errors='replace')
pos=0
for step in ['GRUB_SELECT slot=B','ZUNO_M8 FRAME','CONFIRM_MARKED slot=B','HEALTHY slot=B version=1.3.16','LOGIN_ACTIVE','reboot: Power down']:
    pos=t.index(step,pos)+len(step)
need(not re.search('Kernel panic|Oops:|oom-kill:|Out of memory:|EXT4-fs error|SQUASHFS error|HEALTH_FAILED|CONFIRM_RETRY|ZUNO_RESCUE|File system check failed',t) and t.count('GRUB_SELECT slot=')==1,'control boot health')
need(parent==stamp(src),'parent metadata')
write(out/'verified.json',dict(arch=arch,slot='B',version='1.3.16',parent=known['digest'],trace=sha(log),retries=0))
print('PASS',arch,'unchanged desktop')
