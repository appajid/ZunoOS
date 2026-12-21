"""Complete the missing removal step on private descendants of retained 1.3.16 tests."""
from f17_common import *
api=runpy.run_path(str(scripts/'check-1314-fresh-apps.py'))
desk=api['qa']['desktop']
src='android-installer-1316-r1'
saved=hd.parent/src/'startup-stability-r1'
need(sha(saved/'Evidence-SHA256SUMS')=='abe09fd0488148e13c17509e93ca9142f571ead644f14309b1a923e1ef1f79ef','input receipts')
for arch in sys.argv[1:]:
    need(arch in ('arm64','amd64'),'arch')
    data=read(saved/arch/'fresh1.json')
    parent=bulk.parent/('ZunoOS-'+src)/'startup-stability-r1'/arch/'fresh1-cold.qcow2'
    need(data['slot']=='B' and data['version']=='1.3.16' and data['cold_label']=='fresh1-cold','source')
    digest=sha(parent)
    label='androidkeep-'+str(1+len(list((hd/arch).glob('androidkeep-*'))))
    out=hd/arch/label
    def flow(ui):
        time.sleep(2)
        api['compatibility'](ui,arch,'notepad','remove')
    print('Starting',arch)
    desk['exercise'](arch,'notepad',label,str(parent.with_suffix('')),'reboot',location=(bulk,hd),workflow=flow,expected_slot='B',expected_version='1.3.16',control_root=bulk,screenshot_dir=out,home_shutdown=True)
    trace=(out/'boot.log').read_text(errors='replace')
    ordered(trace,['GRUB_SELECT slot=B','HEALTHY slot=B version=1.3.16','LOGIN_ACTIVE','ZUNO_GUIDED REMOVE_REVIEW','ZUNO_GUIDED REMOVED','reboot: Power down'])
    need(not re.search('Kernel panic|Oops:|oom-kill:|Out of memory:|EXT4-fs error|SQUASHFS error',trace),'health')
    frozen(parent,digest)
    save(out/'result.json',dict(parent=str(parent),digest=digest,source=data,slot='B',disk=checkdisk(bulk/arch/(label+'.qcow2'),parent)))
    print('PASS',arch)
