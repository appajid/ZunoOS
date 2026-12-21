"""Prepare only the two pin documents for the offline rescue signer."""
from core06_r4 import *
from datetime import datetime
need(arch=='both','paired kit')
home=other/'Rescue-1.3.19-R4'
target=home/'Offline-Signing'
need(not home.exists() and not home.is_symlink(),'new kit required')
packet=out/'Offline-Signing'
packet.mkdir()
source=handoff/'Offline-Signing'
signer='sign-managed-alpha-offline.py'
request='signing-request.json'
need(source.resolve()==source and sha(source/request)==request_id
     and sha(source/signer)=='c9277e6f79622989e7ebe97c5ae782df36b13adf14aeda00a057b9ab34a3cc8a','original rescue signer')
req=read(source/request)
need(req['purpose']=='managed-alpha-qemu-1.3.10-rescue' and req['channel']=='managed-alpha'
     and req['enrollment_manifest_sha256']==enrollment and set(req['leaf_der_sha256'])=={'rescue'},'signing roles')
req['scope']='ZunoOS 1.3.19 R4 QEMU only. Fixed A/B SquashFS verification before mount, compressed ARM64 kernel. Only two rescue template pins. Original 1.3.10 A and signed 1.3.19 B payloads unchanged.'
shutil.copyfile(source/signer,packet/signer)
shutil.copyfile(trust/'enrollment.txt',packet/'enrollment.txt')
need(sha(packet/signer)==sha(source/signer) and sha(packet/'enrollment.txt')==enrollment,'public copies')
summary={}
jobs=[good('slotr4probe','arm64')]
for cpu in ('arm64','amd64'):
    build,b=r4_job('make',cpu)
    boot,t=r4_job('boot',cpu)
    trial,d=r4_job('trial',cpu)
    fault,f=r4_job('fault',cpu)
    jobs.extend([build,boot,trial,fault])
    disk=Path(b['file'])
    need(stable(disk)==b['stamp'] and measure(disk)==b['media'] and
         b['prior']==baseline['assets'][media(cpu)] and sha(build/'assembly.log')==b['assembly']
         and b['recipe']==sha(scripts/'core06-r4-template.sh'),'assembly recheck')
    detail=(build/'assembly.log').read_text(errors='replace')
    available,=re.findall(r'/dev/loop[0-9]+p3 +[0-9]+ +[0-9]+ +([0-9]+) +[0-9]+% +/run/assembly/boot',detail)
    need(int(available)>0 and int(available)<=b['capacity']-b['used'],'boot availability')
    bundle=baseline['assets'][update(cpu)]
    need(sha(r3/update(cpu))==bundle,'original update')
    need(t['build']==d['build']==f['build']==build.name and t['installer']==b['media']['sha256'] and
          t['old_refused'] and t['original_control'] and all(t[k]==b[k] for k in ['template','pin','worker'])
          and sha(boot/'control.log')==t['control'] and sha(boot/'boot.log')==t['boot'],'rescue recheck')
    need(set(d['valid'])=={'A','B'} and set(f['refused'])=={'damaged','wrong','missing','short'}
         and sha(fault/'fixtures.log')==f['fixtures'],'coverage')
    for slot,row in d['valid'].items():
        log=trial/cpu/('valid-'+slot)/'boot.log'
        need(sha(log)==row['log'] and row['notes']==salvage['hashes'],'desktop identity')
        txt=trace(log,['ZUNO_ROOT VERIFIED slot='+slot,'M12_ENCRYPTED_STATE_UNLOCKED','HEALTHY slot='+slot,
                      'LOGIN_ACTIVE','DOCUMENT_OPEN bytes=24','DOCUMENT_OPEN bytes=22','reboot: Power down'])
        need(not re.search('fsck.squashfs|File system check failed|ZUNO_ROOT REFUSED|Kernel panic|SQUASHFS error',txt),'health')
    for mode,row in f['refused'].items():
        log=fault/cpu/(mode+'.log')
        need(sha(log)==row['log'],'refusal identity')
        trace(log,['GRUB_SELECT slot=B','ZUNO_ROOT REFUSED reason='+row['reason'],'ZUNO_ROOT BLOCKED before_mount=1',
                   'GRUB_SELECT slot=A','ZUNO_ROOT VERIFIED slot=A' if mode in ('damaged','wrong') else 'NO_BOOTABLE_SLOT'])
    name=cpu+'-rescue-template-pin.txt'
    need(req['leaf_der_sha256']['rescue']==refs[cpu]['rescue']['rescue_leaf_der_sha256']
         and req['inputs'][name]==b['previous_pin']!=b['pin'],'old pin')
    shutil.copyfile(build/'rescue-template-pin.txt',packet/name)
    need(sha(packet/name)==b['pin'] and (packet/name).read_bytes()==
         f"ZUNO_RESCUE_PIN_V1\n{cpu} {b['template']}\n".encode(),'new pin')
    req['inputs'][name]=b['pin']
    summary[cpu]=dict(build=build.name,boot=boot.name,path=b['file'],image=t['installer'],template=b['template'],
                      worker=b['worker'],partition=b['partition'],update=bundle,pin=b['pin'],trial=trial.name,fault=fault.name,
                      available=int(available),old=b['previous'],used=b['used'],capacity=b['capacity'],sizes=b['sizes'],kernel=b['kernel'],initrd=b['initrd'],cfg=b['cfg'])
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
write(packet/'Instructions.txt',f"""ZunoOS 1.3.19 R4  |  Managed Alpha  |  QEMU only

The compressed ARM64 kernel and both pre-mount guards are in ZUNOBOOT.\nThe starting system remains 1.3.10 with the CORE-06 update worker.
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
records=sorted((read(p) for p in other.glob('slotr4*-*/serial.json')),key=lambda x:x['start'])
need(all(datetime.fromisoformat(a['end'])<=datetime.fromisoformat(b['start']) for a,b in zip(records,records[1:])), 'overlap')
need({j.name for j in jobs}=={r['task'] for r in records if r['status']==0 and not r['collisions'] and r['samples']>0},'job audit')
retries=[r['task'] for r in records if r['status'] or r['collisions']]
write(out/'audit.json',dict(records=records,accepted=[j.name for j in jobs],excluded=retries,architectures=summary,
                             refusal_checks=tests,request=request_hash,checksums=checks,parent=ipin,review=audit4))
table=[]
for cpu,label in [('arm64','ARM64'),('amd64','x86-64')]:
    row=summary[cpu]
    table.extend([f'### {label}', '',f'Build [{row["build"]}](../{row["build"]}/assembly.log) and read-only boot [{row["boot"]}](../{row["boot"]}/boot.log)', '',
                  f'Candidate on Seagate `{row["path"]}`','', '| SHA-256 | Digest |','|---|---|'])
    for k in ['image','template','partition','worker','pin','update','kernel','initrd','cfg']:
        table.append(f'| {k} | `{row[k]}` |')
    table.extend(['',f'ZUNOBOOT used {row["used"]:,} of {row["capacity"]:,} 1 KiB blocks. Total free {(row["capacity"]-row["used"])/1024:.2f} MiB, available after reserves {row["available"]/1024:.2f} MiB. The previous engineering copy used {row["old"]:,}. Kernel and initrd sizes were {row["sizes"][0]:,} and {row["sizes"][1]:,} bytes.',
        '',f'[Desktop checks](../{row["trial"]}/verified.json) · [Fault cases](../{row["fault"]}/verified.json)',''])
write(out/'Verified-results.md','\n'.join([
    '# CORE-06 · 1.3.19 R4 pre-signing checks','',
    '**Awaiting two offline rescue signatures.** The staged images retain stale CMS files for refusal testing. Do not use as installation media. Physical ARM64 pending. Beta remains on hold.','',
    '## Build and QEMU results','',
    'The signed R3 index and inventory anchor both inputs. Only ZUNOBOOT changed inside each compact template. The external installer pin was updated. The original rescue tool, recovery initramfs, starting A root (1.3.10), bounded updater and signed 1.3.19 update bundles were preserved. The build checked ZUNOBOOT, C2ROOT and C2PAYLOAD after unmounting.',
    'ARM64 GRUB uses gzio and gzip -n -6. Decompression matched the original kernel byte for byte. The EFI partition was unchanged. The reference is the uncompressed guarded trial, not the smaller unguarded R3 boot partition.',
    'Each read-only rescue boot passed its five root filesystem checks and refused the R3 CMS on the revised pin. The host verified that CMS on its original document first. Guest readback covered the template, A root, updater, guard initrd, kernel and GRUB configuration.',
    'ARM64 rescue logged firmware image-start failures and GRUB serial-port and terminal lookup errors before reaching the rescue prompt. The R3 and R4 read-only rescue logs show the same messages. The guest console worked for the checks. Those earlier diagnostics remain unresolved.','',
    'For desktop tests the build copied the new boot partition onto an expendable child of a previously installed two-slot R3 disk. The existing slot state was restored. Four cold boots verified the selected root before mount, reached encrypted unlock, login and Files, reopened maple.txt and willow.txt and shut down. These tests do not establish a signed R4 installation.',
    'On each architecture a damaged B payload and wrong slot failed before mount and reached verified A. Missing verifier and interrupted reader blocked both slots and required recovery. No unlock was attempted during those tests. The original fsck.squashfs warning and the earlier tests remain in the [R3 record](../slotr3guardreview-both-1/Verified-results.md).',
    'The fixed hashes cover exactly this A/B pair. New root payloads require matching authenticated boot metadata. The boot partition itself still needs a trusted boot chain for tamper resistance. This guard alone cannot authenticate changes to its own verifier.',
    '','## Isolation','',
    'The shared queue serialized disk work and QEMU runs. The [audit](audit.json) lists records through the last guest. See serial.json for the signing-kit stage. Excluded attempts: '+(', '.join(retries) or 'none')+'.',
    'The builder VM has a separate temporary system disk. It logged “Warning: fsck not present, so skipping root file system” before assembly. Its temporary root was unchecked at startup. Acceptance required explicit post-build filesystem checks, guest results and independent image readback.',
    '',*table,'## Signing handoff','',
    'The [offline kit](../Rescue-1.3.19-R4/Offline-Signing/Instructions.txt) includes two rescue pins and public inputs only. Invalid request digest, wrong certificate, two altered inputs and wrong role were rejected with disposable fixtures. No production keys were accessed.',
    '',f'Request SHA-256 `{request_hash}`','',f'SHA256SUMS SHA-256 `{checks}`','',
    'Next verify the returned CMS files, seal new copies, repeat clean installs, recovery binding, picker updates, rollback and boot checks. Prepare a new release index after qualification. Nothing published or deployed.','']))
home.mkdir()
packet.rename(target)
verify_kit(target)
finish(report=sha(out/'Verified-results.md'),audit=sha(out/'audit.json'),request=request_hash,checksums=checks,
       kit=str(target),architectures=summary)
print('PASS',target,checks,request_hash)
