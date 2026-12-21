"""Consolidate only serial, successful R4 CMS tests from the frozen package."""
from core06_r4_index import *
need(arch=='both','combined review')
sig,cpin=authenticate_r4()
changed=digest(blob+b'\n')
doc=json.loads(blob,object_pairs_hook=verify['parse_object'])
rows={r['path']:r for r in doc['artifacts']}
need(len(rows)==len(doc['artifacts'])==8 and doc['candidate']==cid and set(verify['MEDIA'])<=rows.keys(),'package')
control=good('slotr4replay','both')
v=read(control/'verified.json')
need(v['index']==ipin and v['prior_cms']==old_cms and v['cms']==cpin and v['accepted'] and v['original_accepted'] and v['old_signature_refused']
     and b'CMS_verify:content verify error' in (control/'R4.log').read_bytes(),'R3 control')
jobs={}
files=set()
sessions=[control]
logs=[]
evidence_files=[Path(__file__).parent/name for name in ('core06_r4_index.py','f18_slotr4replay.py','f18_slotr4cms.py','f18_slotr4cmsaudit.py','core06_guest.py','core06_guest.sh')]
evidence_files+=[sigpath,index_path,r4/'SHA256SUMS',control/'R3.log',control/'R4.log']
for cpu,label in [('arm64','ARM64'),('amd64','x86-64')]:
    folder=good('slotr4cms',cpu)
    jobs[cpu]=folder.name
    sessions.append(folder)
    v=read(folder/'verified.json')
    log=folder/(cpu+'.serial.log')
    evidence_files.append(log)
    names={n for n,r in rows.items() if r['arch'] in ('all',cpu)}
    need(v['index']==ipin and v['cms']==cpin and v['enrollment']==enrollment and
         v['altered_index']==changed!=ipin and v['phase']=='signed' and v['candidate']==cid and v['arch']==cpu
         and v['accepted'] and v['altered_refused'] and v['physical_arm64']=='pending' and not v['release']
         and v['reason']=='CMS_verify:content verify error' and sha(log)==v['serial_sha256']
         and v['checksums']==pins['checksums'] and set(v['guest_checked'])==names and len(names)==6,'guest facts')
    lines=log.read_text(errors='replace').splitlines()
    markers=['/mnt/enrolled-public/bootstrap/leaf.pem: OK','CMS Verification successful',
        f'ZUNO_1319_R4_PRODUCTION_INDEX_VERIFIED {cpu} {ipin}',cpin+'  /run/zuno-rc1/release-index.cms',
        changed+'  /run/zuno-rc1/altered.json','CMS Verification failure',
        f'ZUNO_1319_R4_ALTERED_INDEX_REFUSED {cpu}', 'release-index.json: OK',
        f'ZUNO_1319_R4_CONTENT_VERIFIED {cpu} signed','ZUNO_RC1_EXIT=0']
    positions=[lines.index(m) for m in markers]
    need(positions==sorted(positions) and all(lines.count(m)==1 for m in markers)
         and any(v['reason'] in l for l in lines[positions[5]+1:positions[6]])
         and all(lines.count(n+': OK')==1 for n in names),'guest log evidence')
    files.update(names)
    logs.append(f'| [{label}]({log.as_uri()}) | Accepted | Refused on content mismatch | 6/6 |')
need(files==set(rows),'coverage')
runs=[]
cutoff=read(packet/'serial.json')['end']
for folder in sessions:
    s=read(folder/'serial.json')
    need(s['task']==folder.name and s['samples']>0 and s['status']==0 and not s['collisions'] and
         cutoff<=s['start']<=s['end'],'serialization')
    cutoff=s['end']
    runs.append(s)
    evidence_files.extend(folder/k for k in ['serial.json','console.log','verified.json'])
need(frozen_r4()==(frozen,pins) and sigpath.read_bytes()==sig,'stable package and signature')
audit=out/'audit.json'
write(audit,dict(index=ipin,cms=cpin,altered=changed,enrollment=enrollment,control=control.name,jobs=jobs,
    artifacts=sorted(files),queue=runs,package=str(r4),physical_arm64='pending',release=False))
manifest=out/'evidence.sha256'
write(manifest,''.join(f'{sha(path)}  {path}\n' for path in [*evidence_files,audit]))
report=out/'Verified-results.md'
lines=['# ZunoOS 1.3.19 R4 · Managed Alpha','',
    '## CORE-06 signed release index','',
    'Both QEMU guests authenticated the same detached CMS using the enrolled bootstrap certificate. '
    'Each refused a temporary copy of the index with one newline appended. OpenSSL reported a content verification error in both guests. '
    'The original index and package were read-only.','',
    '| Guest transcript | Original index | Altered copy | Artifacts |',
    '| --- | --- | --- | ---: |',*logs,'',
    'Each guest verified its own rescue image and update bundle plus the four shared files. Together the guests covered all eight indexed files. '
    'Both guests checked the public enrollment, bootstrap certificate chain, code signing purpose and revocation list. '
    'The CMS digest below was measured from the public file on HD2. The trust anchors were the enrolled certificates and previously recorded index and enrollment hashes. '
    'The separate host control accepted the R3 CMS only for the R3 index and rejected it for R4.','',
    '## SHA-256 records','',
    f'- [Seagate release index]({index_path.as_uri()}) `{ipin}`',
    f'- [Public CMS on HD2]({sigpath.as_uri()}) `{cpin}`',
    f'- Modified guest copy `{changed}`',
    f'- Public enrollment `{enrollment}`','',
    'The previous signing-kit evidence uses two script paths that have since changed. The host control checked the archived originals of f18_queue.py and roadmap_progress.py '
    f'against the original evidence hashes in [pre-signing-scripts]({(handoff/"pre-signing-scripts").as_uri()}).','',
    '## Execution order','',
    '| Queue record | Started (IST) | Finished (IST) | Overlaps detected |',
    '| --- | --- | --- | ---: |']
for folder,s in zip(sessions,runs):
    lines.append(f"| [{folder.name}]({(folder/'serial.json').as_uri()}) | {s['start'][:19]} | {s['end'][:19]} | 0 |")
lines+=['',f'[Audit]({audit.as_uri()}) · [Evidence checksums]({manifest.as_uri()})','',
        'Network-disabled checker guests used 768 MiB of RAM and two vCPUs each. ARM64 used HVF and x86-64 used TCG. '
        'This gate covers package authentication and file integrity. A new signed-package installation rehearsal and physical ARM64 testing remain pending. '
        'Beta remains on hold. Nothing was published or deployed.','']
write(report,'\n'.join(lines))
write(out/'verified.json',dict(arch=arch,index=ipin,cms=cpin,altered_index=changed,coverage=len(files),jobs=jobs,
    candidate=cid,report=sha(report),evidence=sha(manifest),audit=sha(audit),physical_arm64='pending',release=False))
print('Verified both guests and all eight artifacts',cpin)
