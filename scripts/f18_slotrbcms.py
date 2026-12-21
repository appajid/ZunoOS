"""Verify the owner's detached 1.3.19 R2 CMS without changing the frozen package."""
from core06_r2 import *
package=r2
evidence=other/'Rescue-1.3.19-R2'
candidate=rid
from types import SimpleNamespace
import core06_guest

receipt=result('kit','both')
control=result('replay','both')
ipin=control['index']
need(control['old_signature_refused'] and ipin==result('freeze','both')['index']==receipt['index'],'revision binding')
need(sha(evidence/'Index-Offline-Signing/SHA256SUMS')==receipt['kit_manifest']==control['kit'],'kit')
cpin=os.environ.get('ZUNO_R2_CMS_SHA256','')
need(re.fullmatch('[a-f0-9]{64}',cpin) and cpin!=r1cms,'owner R2 signature digest required')
need(evidence.resolve()==evidence,'public directory')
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
need(read(good('slotrbcheck',arch)/'verified.json')['index']==ipin,'preflight binding')
need(checks[media(arch)]==result('make')['sha256'] and checks[update(arch)]==parent_info()[1][update(arch)],'asset linkage')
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
need(projection==sums.read_bytes() and digest(projection)==result('freeze','both')['checksums'],'projection')
tracked=[package/name for name in checks]+[sigpath,sums]
before=[stamp(p) for p in tracked]
args=SimpleNamespace(phase='signed',candidate='1319-r2',evidence=out,enrollment=trust,package=package,
                     expected_index_sha256=ipin,expected_enrollment_sha256=enrollment)
print('Host CMS and release binding passed. Starting',arch,flush=True)
record=core06_guest.run(arch,(base/('a32cleanup-r1-'+arch)).resolve(),args,sig,digest(projection))
log=out/(arch+'.serial.log')
text=log.read_bytes().replace(b'\r',b'').decode(errors='replace')
altered=digest(blob+b'\n')
markers=['CMS Verification successful',f'ZUNO_1319_R2_PRODUCTION_INDEX_VERIFIED {arch} {ipin}',
         cpin+'  /run/zuno-rc1/release-index.cms',altered+'  /run/zuno-rc1/altered.json',
         'CMS_verify:content verify error',f'ZUNO_1319_R2_ALTERED_INDEX_REFUSED {arch}',
         'release-index.json: OK',f'ZUNO_1319_R2_CONTENT_VERIFIED {arch} signed','ZUNO_RC1_EXIT=0']
pos=0
for m in markers:pos=text.index(m,pos)+len(m)
need(all(text.splitlines().count(name+': OK')==1 for name in files+[index.name]),'guest artifact results')
need(not re.search('File system check failed|fsck exited|I/O error|Kernel panic|EXT4-fs error|: FAILED',text),'guest diagnostic')
need([stamp(p) for p in tracked]==before and sha(sigpath)==cpin and sha(index)==ipin and sha(log)==record['serial_sha256'],'changed inputs')
write(out/'verified.json',dict(**record,release_index=ipin,cms=cpin,enrollment=enrollment,altered_index=altered,
        alteration='one appended LF in guest temporary copy',accepted=True,altered_refused=True,reason='CMS_verify:content verify error',
        guest_checked=files,physical_arm64='pending'))
print('PASS',arch,'signed index accepted, altered index rejected, media verified')
