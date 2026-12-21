"""Prepare only the two pin documents for the offline rescue signer."""
from core06_r3 import *
from datetime import datetime
need(arch=='both','paired kit')
home=other/'Rescue-1.3.19-R3'
target=home/'Offline-Signing'
need(not home.exists() and not home.is_symlink(),'new kit required')
packet=out/'Offline-Signing'
packet.mkdir()
source=base/'first-picker-1312-r1/Offline-Signing'
signer='sign-managed-alpha-offline.py'
request='signing-request.json'
need(source.resolve()==source and sha(source/request)=='96e2b22224d93416a1ffe3e9f7ec5c1eb90d516d56307325cb74ebfe01ae211b'
     and sha(source/signer)=='c9277e6f79622989e7ebe97c5ae782df36b13adf14aeda00a057b9ab34a3cc8a','original rescue signer')
req=read(source/request)
need(req['purpose']=='managed-alpha-qemu-1.3.10-rescue' and req['channel']=='managed-alpha'
     and req['enrollment_manifest_sha256']==enrollment and set(req['leaf_der_sha256'])=={'rescue'},'signing roles')
req['scope']='ZunoOS 1.3.19 R3 QEMU only. Rebuilt 1.3.10 slot A with bounded updater. Sign two rescue pins only. Fallback slot B and signed 1.3.19 updates unchanged.'
shutil.copyfile(source/signer,packet/signer)
shutil.copyfile(trust/'enrollment.txt',packet/'enrollment.txt')
need(sha(packet/signer)==sha(source/signer) and sha(packet/'enrollment.txt')==enrollment,'public copies')
summary={}
staged,s=prior_job('stage','both')
jobs=[staged]
for cpu in ('arm64','amd64'):
    root,v=root_for(cpu)
    build,b=prior_job('make',cpu)
    boot,t=prior_job('boot',cpu)
    jobs.extend([build,boot])
    inp=s['inputs'][cpu]
    need(stable(root)==inp['root'] and stable(r2/media(cpu))==inp['parent'] and
         stable(r2/update(cpu))==inp['bundle'] and stable(Path(b['file']))==b['stamp'],'stable sources')
    need(b['prior']==inp['rescue'] and inp['bundle_sha256']==assets[update(cpu)]
         and b['root_sha256']==inp['root_sha256']==v['A']['prefix_sha256']
         and b['worker']==inp['updater'] and b['partition']==v['A']['partition_sha256']
         and b['checks']==['C2ROOT','C2PAYLOAD'] and sha(build/'assembly.log')==b['assembly'],'rebuilt root')
    need(t['build']==build.name and t['installer']==b['media']['sha256'] and t['old_refused'] and t['original_control']
         and all(t[k]==b[k] for k in ['root_sha256','template','pin','worker'])
         and sha(boot/'control.log')==t['control'] and sha(boot/'boot.log')==t['boot'],'rescue evidence')
    name=cpu+'-rescue-template-pin.txt'
    need(req['leaf_der_sha256']['rescue']==refs[cpu]['rescue']['rescue_leaf_der_sha256']
         and req['inputs'][name]==b['previous_pin']!=b['pin'],'old pin')
    shutil.copyfile(build/'rescue-template-pin.txt',packet/name)
    need(sha(packet/name)==b['pin'] and (packet/name).read_bytes()==
         f"ZUNO_RESCUE_PIN_V1\n{cpu} {b['template']}\n".encode(),'new pin')
    req['inputs'][name]=b['pin']
    summary[cpu]=dict(build=build.name,boot=boot.name,path=b['file'],image=t['installer'],template=b['template'],
                      worker=b['worker'],partition=b['partition'],update=inp['bundle_sha256'],pin=b['pin'])
need(len(req['inputs'])==len(set(req['inputs'].values()))==2,'two unique pins')
write(packet/request,req)
request_hash=sha(packet/request)
write(packet/'sign-offline.sh',f"""#!/bin/sh
set -eu
cd "$(dirname "$0")"
umask 077
/usr/bin/shasum -a 256 -c SHA256SUMS
if [ -e ../public-signatures ] || [ -L ../public-signatures ]; then
    echo "Existing export found. Preserve it for verification." >&2
    exit 1
fi
exec /opt/homebrew/bin/python3 -IB {signer} --packet . --enrollment enrollment.txt \\
  --custody "/Volumes/ZunoOS Keys/ZunoOS-Alpha" --output "$PWD/../public-signatures" \\
  --expected-request-sha256 {request_hash} --openssl {openssl}
""")
write(packet/'Instructions.txt',f"""ZunoOS 1.3.19 R3  |  Managed Alpha  |  QEMU only

The starting system remains 1.3.10 with the CORE-06 update worker.
The two new rescue pins cover the installer templates. The signed 1.3.19 updates remain unchanged.

Disconnect networking and mount the encrypted ZunoOS Keys image locally.
Check SHA256SUMS against the independently supplied digest before running sh sign-offline.sh.
Compare the displayed request digest with {request_hash}
Check that only the two rescue pin documents are listed.
Type SIGN-ALPHA and enter only the rescue leaf passphrase in the offline terminal.
Keep all keys and passphrases offline. Eject the key image before reconnecting.

Return only the two files from the public-signatures folder next to Offline-Signing.
  amd64-rescue.cms
  arm64-rescue.cms
Preserve any existing export. Stop on an error or mismatch.
""")
subprocess.run(['/bin/sh','-n',packet/'sign-offline.sh'],check=True)
# Every signer invocation targets a disposable directory with no usable signing material.
tests=[]
with tempfile.TemporaryDirectory(dir=scratch) as tmp:
    temp=Path(tmp)
    fixture=temp/'packet'
    shutil.copytree(packet,fixture)
    dummy=temp/'stub/private/rescue'
    dummy.mkdir(parents=True)
    (dummy/'leaf.key.pem').touch()
    shutil.copyfile(trust/'update/leaf.pem',dummy/'leaf.pem')
    def refused(message,expected=request_hash):
        p=subprocess.run([sys.executable,'-IB',fixture/signer,'--packet',fixture,'--custody',temp/'stub',
                          '--enrollment',fixture/'enrollment.txt','--output',temp/'result','--openssl',openssl,
                          '--expected-request-sha256',expected],capture_output=True,text=True,stdin=subprocess.DEVNULL,timeout=20)
        need(p.returncode==2 and message in p.stderr and not (temp/'result').exists(),(message,p.stderr))
        tests.append(message)
    refused('Signing request digest differs','0'*64)
    refused('The rescue signer does not match the approved enrollment')
    for name in req['inputs']:
        (fixture/name).write_bytes((packet/name).read_bytes()+b'!')
        refused('Input digest mismatch: '+name)
        shutil.copyfile(packet/name,fixture/name)
    bad=dict(req,leaf_der_sha256={'update':req['leaf_der_sha256']['rescue']})
    (fixture/request).write_text(json.dumps(bad))
    refused('Request file list or signing roles differ',sha(fixture/request))
files={p.name:sha(p) for p in packet.iterdir()}
need(set(files)==set(req['inputs'])|{signer,request,'sign-offline.sh','enrollment.txt','Instructions.txt'},'public allowlist')
write(packet/'SHA256SUMS',''.join(f'{files[n]}  {n}\n' for n in sorted(files)))
checks=sha(packet/'SHA256SUMS')
def verify_kit(location):
    need(sha(location/'SHA256SUMS')==checks and {p.name for p in location.iterdir()}==set(files)|{'SHA256SUMS'}
         and all(p.is_file() and p.resolve()==p for p in location.iterdir()),'kit contents')
    subprocess.run(['/usr/bin/shasum','-a','256','-c','SHA256SUMS'],cwd=location,check=True)
verify_kit(packet)
records=sorted((read(p) for p in other.glob('slotr3*-*/serial.json')),key=lambda x:x['start'])
need(all(datetime.fromisoformat(a['end'])<=datetime.fromisoformat(b['start']) for a,b in zip(records,records[1:])), 'overlap')
need({j.name for j in jobs}=={r['task'] for r in records if r['status']==0 and not r['collisions'] and r['samples']>0},'job audit')
retries=[r['task'] for r in records if r['status'] or r['collisions']]
write(out/'audit.json',dict(records=records,accepted=[j.name for j in jobs],excluded=retries,architectures=summary,
                             refusal_checks=tests,request=request_hash,checksums=checks,parent=ip,review=review_hash))
table=[]
for cpu,label in [('arm64','ARM64'),('amd64','x86-64')]:
    row=summary[cpu]
    table.extend([f'### {label}', '',f'Build [{row["build"]}](../{row["build"]}/assembly.log) and read-only boot [{row["boot"]}](../{row["boot"]}/boot.log)', '',
                  f'Candidate on Seagate `{row["path"]}`','', '| SHA-256 | Digest |','|---|---|'])
    for k in ['image','template','partition','worker','pin','update']:
        table.append(f'| {k} | `{row[k]}` |')
    table.append('')
write(out/'Verified-results.md','\n'.join([
    '# CORE-06 · ZunoOS 1.3.19 R3 installer preparation','',
    '**Awaiting two offline rescue signatures.** These QEMU build images are unsuitable for installation until sealed and retested. Physical ARM64 is pending.','',
    '## Verified scope','',
    'The signed R2 index, its enrollment and both source images were authenticated. The two signed 1.3.19 update bundles and original installers stayed unchanged.',
    'Each new compact template carries the previously tested 1.3.10 slot A root with the bounded updater. The build checked every byte outside A against the previous template, including fallback B. The recovery tool, initramfs and remaining files matched. Both installer filesystems completed all five read-only check passes.',
    'Each rebuilt installer booted in its own QEMU architecture with read-only drives. The old rescue signature verified against its original document on the host. It failed against the revised document on the host and the guest refused it with exit 2. The guest independently checked the template, A partition, updater and picker files. Image readback matched after shutdown.',
    'The [earlier engineering runs](../slotmemreview-both-1/review.json) tested updater memory behavior. This stage verified the exact root in each installer. Fresh installation, rollback and memory measurements on sealed R3 media remain pending.','',
    '## Isolation and retries','',
    'The shared queue serialized builds, disk scans and target boots. Accepted stages had no detected overlap. See [audit](audit.json) for timings and exclusions. Excluded attempts: '+', '.join(retries)+'.',
    'The first ARM64 build checked the expanded desktop size against the compact template and stopped before writing A. The corrected check uses the 2,756 MiB source size. The retry used a fresh copy.',
    'The separate build VM logged “Warning: fsck not present, so skipping root file system” while mounting its own temporary system disk before the builder shell started. That disk received no startup check. The installer root and payload were checked explicitly after unmounting, and the target rescue boot had to verify its own root before reaching the console.',
    '',*table,'## Signing handoff','',
    'The [offline kit](../Rescue-1.3.19-R3/Offline-Signing/Instructions.txt) contains only public inputs and signing tools. Five isolated negative controls covered a wrong request digest, mismatched certificate, each altered pin and incorrect role. No production key was accessed.',
    '',f'Request SHA-256 `{request_hash}`','',f'SHA256SUMS SHA-256 `{checks}`','',
    'Next, verify both returned rescue signatures and seal new copies. Recheck installation, recovery binding, update memory and rollback on both architectures before signing a new release index. No publication or deployment.','']))
home.mkdir()
packet.rename(target)
verify_kit(target)
finish(report=sha(out/'Verified-results.md'),audit=sha(out/'audit.json'),request=request_hash,checksums=checks,
       kit=str(target),signatures_pending=True,architectures=summary)
print('PASS',target,checks,request_hash)
