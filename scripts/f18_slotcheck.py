"""Independent, read-only, architecture-specific guest checks of the frozen image."""
from core06 import *
package=release
candidate=identity
from f18_vm import strict_fsck
from types import SimpleNamespace
import core06_guest
p,inventory,expected_hashes=frozen()
index=package/'release-index.json'
need(sha(index)==p['index'] and not (package/'release-index.cms').exists(),'pending index')
doc=read(index)
need(doc['candidate']==candidate and doc['enrollment_sha256']==enrollment and sha(trust/'enrollment.txt')==enrollment,'identity')
rows=doc['artifacts']
checks={row['path']:row['sha256'] for row in rows}
need(len(rows)==len(checks)==8 and checks[media(arch)]==inventory[arch]['rescue']['sealed_installer_sha256'] and checks[update(arch)]==inventory[arch]['update']['bundle_sha256'],'artifact identity')
for row in rows:
    path=package/row['path']
    need(path.resolve()==path and path.is_relative_to(package) and path.stat().st_size==row['bytes'] and not path.stat().st_mode&0o222,'files')
checks[index.name]=p['index']
expected=''.join(f'{checks[k]}  {k}\n' for k in sorted(checks))
need((package/'SHA256SUMS').read_text()==expected and digest(expected.encode())==p['checksums'],'projection')
args=SimpleNamespace(phase='preflight',candidate='1319-r1',evidence=out,enrollment=trust,
    package=package,expected_index_sha256=p['index'],expected_enrollment_sha256=enrollment)
record=core06_guest.run(arch,(base/('a32cleanup-r1-'+arch)).resolve(),args,b'',p['checksums'])
raw=(out/(arch+'.serial.log')).read_text(errors='replace').replace('\r','')
for label in ('C2ROOT','C2PAYLOAD'):strict_fsck(raw,label)
need(not re.search(r'File system check failed|fsck exited|EXT4-fs error|I/O error|Free inodes count wrong|[Ff]ix\?|Kernel panic|UNCORRECTED|skipping journal',raw),'storage diagnostic')
need(all(k+': OK' in raw.splitlines() for k in checks if not k.startswith('media/') or k.startswith('media/'+arch+'/')),'incomplete readback')
write(out/'verified.json',dict(**record,index=p['index'],ext4=['C2ROOT','C2PAYLOAD'],artifact_readback=True))
