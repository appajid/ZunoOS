from core06_r3 import *
need(arch=='both','pair')
inputs={}
for cpu in ('arm64','amd64'):
    root,v=root_for(cpu)
    info=stable(root)
    need(sha(root)==v['A']['prefix_sha256'] and stamp(root)==info,'exact tested root')
    signed=r2/update(cpu)
    bundle_stamp=stable(signed)
    need(sha(signed)==assets[update(cpu)] and stamp(signed)==bundle_stamp,'unchanged signed update')
    original=r2/media(cpu)
    original_stamp=stable(original)
    old=result('make',cpu)
    need(measure(original)['sha256']==old['sha256']==assets[media(cpu)]==refs[cpu]['rescue']['sealed_installer_sha256'],'rescue')
    inputs[cpu]=dict(root=info,parent=original_stamp,bundle=bundle_stamp,updater=v['tool']['hash'],
                     root_sha256=v['A']['prefix_sha256'],rescue=old['sha256'],bundle_sha256=v['bundle'])
    print('R2 signed installer, update and tested replacement root verified',cpu,flush=True)
finish(inputs=inputs)
