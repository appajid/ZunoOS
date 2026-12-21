"""Verify the owner's detached 1.3.19 R1 CMS without changing the frozen package."""
from core06 import *
package=release
evidence=other
candidate=identity
from types import SimpleNamespace
import core06_guest

receipt=read(good('slotindex','both')/'receipt.json')
ipin=receipt['index']
need(ipin==frozen()[0]['index'] and sha(evidence/'Index-Offline-Signing/SHA256SUMS')==receipt['kit_manifest'],'kit')
sigfile=evidence/'release-index.cms'
need(sigfile.is_file() and sigfile.resolve()==sigfile and 0<sigfile.stat().st_size<=65536,'public CMS path')
cpin='e6847960c4c458ff064384d8818f92f0283a3b8c4eb10d78f49eac952f443e3b'
need(sha(sigfile)==cpin,'owner CMS SHA-256')
print('Owner CMS hash matched',cpin)
need(re.fullmatch('[a-f0-9]{64}',cpin),'owner CMS digest')
need(arch in arches,'one guest per queue task')
kit=evidence/'Index-Offline-Signing'
index=package/'release-index.json'
sigpath=evidence/'release-index.cms'
blob=verify['read_small'](index,verify['MAX_INDEX'])
sig=verify['read_small'](sigpath,65536)
need(digest(sig)==cpin and digest(blob)==ipin and (kit/index.name).read_bytes()==blob,'reviewed CMS and index')
need(sha(kit/verifier.name)==sha(verifier),'same enrollment verifier')
verify['check_index_bytes'](openssl,blob,sig,trust,enrollment)
doc=json.loads(blob,object_pairs_hook=verify['parse_object'])
need((doc['candidate'],doc['version'],doc['enrollment_sha256'],doc['channel'],doc['track'])==
    (candidate,'1.3.19',enrollment,'managed-alpha','qemu-alpha'),'candidate')
rows=doc['artifacts']
checks={r['path']:r['sha256'] for r in rows}
need(len(checks)==len(rows)==8 and set(verify['MEDIA'])<=checks.keys() and
     checks['inventory/source-inventory.json']==doc['source_inventory_sha256'],'index coverage')
need(read(good('slotcheck',arch)/'verified.json')['index']==ipin,'preflight binding')
files=[]
for r in rows:
    name=r['path']
    p=package/name
    need(p.is_relative_to(package) and p.resolve()==p and p.is_file() and p.stat().st_size==r['bytes'] and
         not p.stat().st_mode&0o222 and (r['arch'],r['kind'])==verify['MEDIA'].get(name,('all','support')),'invalid entry')
    if r['arch'] in ('all',arch):files.append(name)
checks[index.name]=ipin
projection=''.join(f'{checks[k]}  {k}\n' for k in sorted(checks)).encode()
sums=package/'SHA256SUMS'
need(projection==sums.read_bytes() and digest(projection)==read(good('slotfreeze','both')/'pending.json')['checksums'],'projection')
tracked=[package/name for name in checks]+[sigpath,sums]
before=[stamp(p) for p in tracked]
args=SimpleNamespace(phase='signed',candidate='1319-r1',evidence=out,enrollment=trust,package=package,
                     expected_index_sha256=ipin,expected_enrollment_sha256=enrollment)
print('Host CMS and release binding passed. Starting',arch,flush=True)
record=core06_guest.run(arch,(base/('a32cleanup-r1-'+arch)).resolve(),args,sig,digest(projection))
log=out/(arch+'.serial.log')
text=log.read_bytes().replace(b'\r',b'').decode(errors='replace')
altered=digest(blob+b'\n')
markers=['CMS Verification successful',f'ZUNO_1319_R1_PRODUCTION_INDEX_VERIFIED {arch} {ipin}',
         cpin+'  /run/zuno-rc1/release-index.cms',altered+'  /run/zuno-rc1/altered.json',
         'CMS_verify:content verify error',f'ZUNO_1319_R1_ALTERED_INDEX_REFUSED {arch}',
         'release-index.json: OK',f'ZUNO_1319_R1_CONTENT_VERIFIED {arch} signed','ZUNO_RC1_EXIT=0']
pos=0
for m in markers:pos=text.index(m,pos)+len(m)
need(all(text.splitlines().count(name+': OK')==1 for name in files+[index.name]),'guest artifact results')
need(not re.search('File system check failed|fsck exited|I/O error|Kernel panic|EXT4-fs error|: FAILED',text),'guest diagnostic')
need([stamp(p) for p in tracked]==before and sha(sigpath)==cpin and sha(index)==ipin and sha(log)==record['serial_sha256'],'changed inputs')
write(out/'verified.json',dict(**record,release_index=ipin,cms=cpin,enrollment=enrollment,altered_index=altered,
        alteration='one appended LF in guest temporary copy',accepted=True,altered_refused=True,reason='CMS_verify:content verify error',
        guest_checked=files,physical_arm64='pending'))
print('PASS',arch,'signed index accepted, altered index rejected, media verified')
