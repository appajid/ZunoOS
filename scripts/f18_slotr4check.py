"""Independent, read-only, architecture-specific guest checks of the frozen image."""
from core06_r4_package import *
package=r4
candidate=cid
from types import SimpleNamespace
import core06_guest
need(arch in arches,'guest target')
folder,p=frozen_r4()
data=read(package/'inventory/source-inventory.json')
inv=data['architectures']
seal,s=signed_job('seal',arch)
sig=auth()[arch]
rescue=inv[arch]['rescue']
need(data['prior_index_sha256']==ipin and data['prior_cms_sha256']==cpin and data['rescue_signing_request_sha256']==request_id
     and inv[arch]['update']==refs[arch]['update'] and rescue['sealed_installer_sha256']==s['sealed']['sha256']
     and rescue['cms_sha256']==sig['signature'] and rescue['signed_pin_sha256']==sig['pin']
     and rescue['template_sha256']==sig['template'] and rescue['updater_sha256']==s['worker'],'inheritance')
make,m=r4_job('make',arch)
g=rescue['boot_integrity']
need(s['build']==make.name and g['kernel_sha256']==m['kernel'] and g['initrd_sha256']==m['initrd']
     and g['grub_config_sha256']==m['cfg'] and g['verifier_sha256']==m['guard']
     and g['root_b_bytes']==inv[arch]['root_bytes'] and g['root_a_bytes']==2**30
     and rescue['slot_a_partition_sha256']==m['reference']['A'] and inv[arch]['root_sha256']==m['reference']['B'],'R4 boot pins')
index=package/'release-index.json'
need(sha(index)==p['index'] and not (package/'release-index.cms').exists(),'pending index')
doc=read(index)
need(doc['version']=='1.3.19' and doc['schema']==1 and doc['track']=='qemu-alpha' and doc['channel']=='managed-alpha','index scope')
need(doc['candidate']==candidate and doc['enrollment_sha256']==enrollment and sha(trust/'enrollment.txt')==enrollment,'identity')
rows=doc['artifacts']
checks={row['path']:row['sha256'] for row in rows}
need(len(rows)==len(checks)==8 and checks[media(arch)]==inv[arch]['rescue']['sealed_installer_sha256'] and checks[update(arch)]==inv[arch]['update']['bundle_sha256'],'artifact identity')
for row in rows:
    need(verify['MEDIA'].get(row['path'],('all','support'))==(row['arch'],row['kind']),'artifact owner')
    path=package/row['path']
    need(path.resolve()==path and path.is_relative_to(package) and path.stat().st_size==row['bytes'] and not path.stat().st_mode&0o222,'files')
need(sha(package/'inventory/source-inventory.json')==doc['source_inventory_sha256']==checks['inventory/source-inventory.json'],'inventory digest')
checks[index.name]=p['index']
expected=''.join(f'{checks[k]}  {k}\n' for k in sorted(checks))
need((package/'SHA256SUMS').read_text()==expected and digest(expected.encode())==p['checksums'],'projection')
args=SimpleNamespace(phase='preflight',candidate='1319-r4',evidence=out,enrollment=trust,
    package=package,expected_index_sha256=p['index'],expected_enrollment_sha256=enrollment)
record=core06_guest.run(arch,(base/('a32cleanup-r1-'+arch)).resolve(),args,b'',p['checksums'])
raw=(out/(arch+'.serial.log')).read_text(errors='replace').replace('\r','')
for label in ('C2ROOT','C2PAYLOAD'):strict_fsck(raw,label)
need(not re.search(r'File system check failed|fsck exited|EXT4-fs error|I/O error|Free inodes count wrong|[Ff]ix\?|Kernel panic|UNCORRECTED|skipping journal',raw),'storage diagnostic')
need(all(k+': OK' in raw.splitlines() for k in checks if not k.startswith('media/') or k.startswith('media/'+arch+'/')),'incomplete readback')
need(frozen_r4()==(folder,p),'stable after QEMU')
package_receipt(**record,index=p['index'],checksums=p['checksums'],ext4=['C2ROOT','C2PAYLOAD'],artifact_readback=True,
                source=folder.name,checked=sorted(k for k in checks if not k.startswith('media/') or k.startswith('media/'+arch+'/')))
