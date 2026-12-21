"""Check the exact signed R4 index and a modified temporary copy in a network-isolated guest."""
from core06_r4_index import *
from types import SimpleNamespace
import core06_guest
need(arch in arches,'single target')
control=read(good('slotr4replay','both')/'verified.json')
need(control['old_signature_refused'] and control['original_accepted'] and control['index']==ipin and control['prior_cms']==old_cms,'replay control')
candidate=cid
index=index_path
package=r4
sig,cpin=authenticate_r4()
need(cpin==control['cms'] and control['accepted'],'same host CMS')
owner=os.environ.get('ZUNO_R4_CMS_SHA256')
if owner:need(owner==cpin,'owner CMS digest')
if arch=='amd64':
    prev=read(good('slotr4cms','arm64')/'verified.json')
    need(prev['cms']==cpin and prev['index']==ipin and prev['accepted'] and prev['altered_refused'],'same CMS in each guest')
doc=json.loads(blob,object_pairs_hook=verify['parse_object'])
need((doc['candidate'],doc['version'],doc['enrollment_sha256'],doc['channel'],doc['track'])==
    (candidate,'1.3.19',enrollment,'managed-alpha','qemu-alpha'),'candidate')
rows=doc['artifacts']
checks={r['path']:r['sha256'] for r in rows}
need(len(checks)==len(rows)==8 and set(verify['MEDIA'])<=checks.keys() and
     checks['inventory/source-inventory.json']==doc['source_inventory_sha256'],'index coverage')
need(read(good('slotr4check',arch)/'verified.json')['index']==ipin,'preflight binding')
need(checks[media(arch)]==signed_job('seal',arch)[1]['sealed']['sha256'] and checks[update(arch)]==baseline['assets'][update(arch)]==signed_job('seal',arch)[1]['bundle'],'asset linkage')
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
need(projection==sums.read_bytes() and digest(projection)==pins['checksums'],'projection')
tracked=[package/name for name in checks]+[sigpath,sums]
before=[stamp(p) for p in tracked]
args=SimpleNamespace(phase='signed',candidate='1319-r4',evidence=out,enrollment=trust,package=package,
                     expected_index_sha256=ipin,expected_enrollment_sha256=enrollment)
print('Host CMS and release binding passed. Starting',arch,flush=True)
record=core06_guest.run(arch,(base/('a32cleanup-r1-'+arch)).resolve(),args,sig,digest(projection))
log=out/(arch+'.serial.log')
text=log.read_bytes().replace(b'\r',b'').decode(errors='replace')
altered=digest(blob+b'\n')
markers=['CMS Verification successful',f'ZUNO_1319_R4_PRODUCTION_INDEX_VERIFIED {arch} {ipin}',
         cpin+'  /run/zuno-rc1/release-index.cms',altered+'  /run/zuno-rc1/altered.json',
         'CMS_verify:content verify error',f'ZUNO_1319_R4_ALTERED_INDEX_REFUSED {arch}',
         'release-index.json: OK',f'ZUNO_1319_R4_CONTENT_VERIFIED {arch} signed','ZUNO_RC1_EXIT=0']
pos=0
for m in markers:pos=text.index(m,pos)+len(m)
need(all(text.splitlines().count(name+': OK')==1 for name in files+[index.name]),'guest artifact results')
need(not re.search('File system check failed|fsck exited|I/O error|Kernel panic|EXT4-fs error|: FAILED',text),'guest diagnostic')
need([stamp(p) for p in tracked]==before and sha(sigpath)==cpin and sha(index)==ipin and sha(log)==record['serial_sha256'],'changed inputs')
need(frozen_r4()==(frozen,pins) and authenticate_r4()==(sig,cpin),'stable and authenticated after readback')
write(out/'verified.json',dict(**record,index=ipin,candidate=cid,release=False,owner_digest_checked=bool(owner),checksums=pins['checksums'],release_index=ipin,cms=cpin,enrollment=enrollment,altered_index=altered,
        alteration='one appended LF in guest temporary copy',accepted=True,altered_refused=True,reason='CMS_verify:content verify error',
        guest_checked=files,physical_arm64='pending'))
print('PASS',arch,'signed index accepted, altered index rejected, media verified')
