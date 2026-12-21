from core06_files import *
packet,inv,assets=frozen()
package=release
ipin=packet['index']
record=inv[arch]
bundle=update(arch)
manifest=record['update']['manifest_sha256']
need(assets[bundle]==record['update']['bundle_sha256'],'inventory bundle')
s=verified_asset(arch,update,assets)
clean=good('slotblank',arch)
p=seed_parent()
before=read(clean/'verified.json')
need(before['index']==ipin and stamp(p)==before['seed'],'verified install')
t=(clean/arch/'install.log').read_text()
binding=re.search(r'BINDING_CREATED sha256=([a-f0-9]{64})',t)
need(binding and binding.group(1)+'  installed.binding' in t,'recovery binding')
folder=work/arch
folder.mkdir(parents=True)
(out/arch).mkdir()
(folder/p.name).symlink_to(p)
a=hash_root(p,folder,2**30,'A')
print('Baseline A and signed bundle checked',arch)
picker=runpy.run_path(str(scripts/'first-picker-installer-1312.py'))
picker['desktop'](arch,'seed','first-update',location=(work,out),media_package=package,
                  update_manifest=manifest,updated_version='1.3.19')
pending=folder/'first-update.qcow2'
confirmed=folder/'first-update-B.qcow2'
lineage(pending,p)
lineage(confirmed,pending)
t=boot(out/arch/'first-update','A','1.3.10',['ZUNO_UPDATE_UI FILES count=1','ZUNO_UPDATE_UI SUBMITTED',
        'INSTALL_WORKER_BEGIN active=A bundle=managed-alpha-update.raucb','ZUNO_TRUST VERIFIED manifest_sha256='+manifest+' payload_verity=1',
        'INSTALL_WORKER_COMPLETE verified_exit=0','ZUNO_UPDATE_UI READY'])
need(t.count('INSTALL_WORKER_BEGIN')==1,'one update')
t=boot(out/arch/'first-update-B','B','1.3.19')
need('CONFIRM_MARKED slot=B' in t and t.index('CONFIRM_MARKED slot=B')<t.index('HEALTHY slot=B'),'confirmed')
b=hash_root(confirmed,folder,record['root_bytes'],'B')
need(b['prefix_sha256']==record['root_sha256'],'B signed payload')
need(a==hash_root(confirmed,folder,2**30,'A'),'A preserved')
files_boot(confirmed,'read-files','B',version)
need(stamp(p)==before['seed'] and stamp(package/bundle)==s,'unchanged sources')
write(out/'verified.json',dict(index=ipin,clean=clean.name,binding=binding.group(1),manifest=manifest,bundle=assets[bundle],staged=stamp(pending),disk=stamp(confirmed),initial_A=a,confirmed_B=b))
print('PASS',arch,'1.3.10 A to 1.3.19 B via desktop picker and verified B contents')
