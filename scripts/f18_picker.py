from f18_desktop import *
inv,assets=inputs()
record=inv[arch]
bundle=update(arch)
manifest=record['update']['manifest_sha256']
need(assets[bundle]==record['update']['bundle_sha256'],'inventory bundle')
s=source(bundle,assets)
clean=completed('clean',arch)
p=root/clean.name/arch/'installed.qcow2'
before=read(clean/'verified.json')
need(before['index']==ipin and stamp(p)==before['disk'],'verified install')
t=(clean/arch/'install.log').read_text()
binding=re.search(r'BINDING_CREATED sha256=([a-f0-9]{64})',t)
need(binding and binding.group(1)+'  installed.binding' in t,'recovery binding')
folder=work/arch
folder.mkdir(parents=True)
(out/arch).mkdir()
(folder/p.name).symlink_to(p)
a=slot_a(p)
print('Baseline A and signed bundle checked',arch)
picker=runpy.run_path(str(scripts/'first-picker-installer-1312.py'))
picker['desktop'](arch,'installed','first-update',location=(work,out),media_package=package,
                  update_manifest=manifest,updated_version='1.3.16')
pending=folder/'first-update.qcow2'
confirmed=folder/'first-update-B.qcow2'
lineage(pending,p)
lineage(confirmed,pending)
t=boot(out/arch/'first-update','A','1.3.10',['ZUNO_UPDATE_UI FILES count=1','ZUNO_UPDATE_UI SUBMITTED',
        'INSTALL_WORKER_BEGIN active=A bundle=managed-alpha-update.raucb','ZUNO_TRUST VERIFIED manifest_sha256='+manifest+' payload_verity=1',
        'INSTALL_WORKER_COMPLETE verified_exit=0','ZUNO_UPDATE_UI READY'])
need(t.count('INSTALL_WORKER_BEGIN')==1,'one update')
t=boot(out/arch/'first-update-B','B','1.3.16')
need('CONFIRM_MARKED slot=B' in t and t.index('CONFIRM_MARKED slot=B')<t.index('HEALTHY slot=B'),'confirmed')
b=hash_root(confirmed,folder,record['root_bytes'],'B')
need(b['prefix_sha256']==record['root_sha256'],'B signed payload')
need(b==read(base/'managed-alpha-1316-index-r1/desktop'/arch/'root-readback.json'),'full B reference')
need(stamp(p)==before['disk'] and stamp(package/bundle)==s,'unchanged sources')
write(out/'verified.json',dict(index=ipin,clean=clean.name,binding=binding.group(1),manifest=manifest,bundle=assets[bundle],disk=stamp(confirmed),initial_A=a,confirmed_B=b))
print('PASS',arch,'1.3.10 A to 1.3.16 B via desktop picker and verified B contents')
