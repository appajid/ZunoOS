"""Prepare a public-only signing packet after independent package validation."""
from core06_r4_package import *
import shlex
package=r4
evidence=handoff
need(arch=='both','both guests required')
frozen,p=frozen_r4()
index=package/'release-index.json'
sessions=[frozen]
checked=set()
for a in ('arm64','amd64'):
    folder=good('slotr4check',a)
    sessions.append(folder)
    v=read(folder/'verified.json')
    need(v['candidate']==cid and v['arch']==a and v['source']==frozen.name and v['checksums']==p['checksums']
         and v['index']==p['index'] and v['serial_sha256']==sha(folder/(a+'.serial.log')) and v['cms']=='pending'
         and v['ext4']==['C2ROOT','C2PAYLOAD'] and v['artifact_readback'] and v['phase']=='preflight','guest validation')
    checked.update(v['checked'])
need(checked==set(p['stamps'])-{'SHA256SUMS'},'coverage')
need(pair()==auth(),'R4 public endorsement replay')
need(sha(verifier)==sha(other/'Rescue-1.3.19-R3/Index-Offline-Signing'/verifier.name),'reviewed verifier')
attempts=sorted((read(f) for phase in ('freeze','check','indexkit') for f in other.glob('slotr4'+phase+'-*/serial.json')),key=lambda v:v['start'])
excluded=[v['task'] for v in attempts if v['collisions'] or v['status'] or v['samples']<=0]
need([v['task'] for v in attempts if v['task'] not in excluded]==[d.name for d in sessions],'job completeness')
write(out/'isolation.json',dict(attempts=attempts,excluded=excluded))
serial=[read(f/'serial.json') for f in sessions]
need(all(a['end']<=b['start'] for a,b in zip(serial,serial[1:])),'ordered stages')
need(not os.path.lexists(package/'release-index.cms') and not os.path.lexists(evidence/'release-index.cms'),'unsigned only')
old=oldkit/'sign-managed-alpha-rc1-index-offline.py'
need(sha(old)=='a3ced7d2251473e7300521627d5d45a4485ab9ae03aa23a2452f3aba00a4df5d','reviewed signer source')
signer=old.read_text()
signer=signer[:signer.index('CANDIDATES =')]+"""CANDIDATES = {
    '1319-r4': ('managed-alpha-1-3-19-qemu-r4', '1.3.19', 'SquashFS verification revision 4', 'SIGN-1319-R4'),
}
"""+signer[signer.index('\ndef main():'):]
signer=signer.replace("default='rc1'","required=True")
signer=signer.replace("    candidate, version, label, confirmation",f"""    if args.expected_index_sha256 != '{p["index"]}' or args.expected_enrollment_sha256 != '{enrollment}':
        parser.error('Unexpected 1.3.19 digest or enrollment')
    candidate, version, label, confirmation""")
target=evidence/'Index-Offline-Signing'
cms=evidence/'release-index.cms'
name='sign-index-offline.py'
wrapper=f"""#!/bin/sh
set -eu
umask 077
test "$#" -eq 1 || {{ echo 'Supply the independently reviewed 1.3.19 index digest.' >&2; exit 2; }}
cd "$(dirname "$0")"
/usr/bin/shasum -a 256 --quiet -c SHA256SUMS
exec /opt/homebrew/bin/python3 -IB {name} --candidate 1319-r4 --index release-index.json --enrollment {shlex.quote(str(trust))} --custody '/Volumes/ZunoOS Keys/ZunoOS-Alpha' --output {shlex.quote(str(cms))} --expected-index-sha256 "$1" --expected-enrollment-sha256 {enrollment}
"""
instructions=f"""ZunoOS Managed Alpha 1.3.19 QEMU revision 4
Private offline signing of the release index

This single bootstrap signature binds the two rebuilt rescue images, the existing
signed update bundles and the supporting records. Signing does not publish the package.
Both signed templates verify the selected SquashFS root before mounting.
The starting slot A is 1.3.10 and the signed slot B update is 1.3.19.
The ARM64 boot kernel is compressed. Do not substitute images or payloads.

Keep the signing Mac offline and HD2 connected. Leave private keys encrypted
until the public kit has been verified. In Terminal run

cd '{target}'
shasum -a 256 SHA256SUMS
shasum -a 256 -c SHA256SUMS
shasum -a 256 release-index.json

Check both digest values against the separate verification report. Stop on any mismatch.
The expected release index digest is {p['index']}.
Mount the owner's encrypted ZunoOS Keys volume while offline. Run

sh sign-offline.sh {p['index']}

Only after checking the displayed digest, confirm with SIGN-1319-R4.
Use the bootstrap leaf passphrase (#6) at the hidden Terminal prompt.
Never send a password, key or encrypted custody image in chat.
The only public signature output is

{cms}

Eject ZunoOS Keys before reconnecting. Return only the public CMS digest.
Signed guest verification and altered-index refusal are separate checks.
"""
paths={name:signer.encode(),verifier.name:verifier.read_bytes(),'sign-offline.sh':wrapper.encode(),
       'Instructions.txt':instructions.encode(),'release-index.json':index.read_bytes()}
need(not target.exists() and not target.is_symlink(),'new kit only')
kit=out/'staging'
kit.mkdir()
for key,data in paths.items():
    need(b'PRIVATE KEY-----' not in data,'unexpected private material')
    with (kit/key).open('xb') as w:w.write(data)
    (kit/key).chmod(0o500 if key=='sign-offline.sh' else 0o400)
write(kit/'SHA256SUMS',''.join(f'{digest(paths[k])}  {k}\n' for k in sorted(paths)))
(kit/'SHA256SUMS').chmod(0o400)
subprocess.run(['/usr/bin/shasum','-a','256','-c','SHA256SUMS'],cwd=kit,check=True)
subprocess.run(['sh','-n','sign-offline.sh'],cwd=kit,check=True)
# Negative tests must not have a path to real custody or a terminal.
with tempfile.TemporaryDirectory(dir=scratch) as tmp:
    tmp=Path(tmp)
    altered=tmp/'altered.json'
    altered.write_bytes(index.read_bytes()+b'\n')
    responses={}
    for case,path,requested,why in [('wrong-digest',index,'0'*64,'Unexpected 1.3.19 digest'),
            ('altered-index',altered,p['index'],'Release index differs from the reviewed hash'),
            ('no-custody',kit/'release-index.json',p['index'],'Mount the original ZunoOS Keys')]:
        proc=subprocess.run([sys.executable,'-IB',kit/name,'--candidate','1319-r4','--index',path,
           '--enrollment',trust,'--custody',tmp/'absent','--output',tmp/'none.cms',
           '--expected-index-sha256',requested,'--expected-enrollment-sha256',enrollment],
           stdin=subprocess.DEVNULL,capture_output=True,text=True)
        need(proc.returncode!=0 and why in proc.stderr and not (tmp/'none.cms').exists(),(case,proc.stderr))
        responses[case]=proc.stderr.splitlines()[-1]
    write(out/'dry-run.json',responses)
kit.rename(target)
subprocess.run(['/usr/bin/shasum','-a','256','-c','SHA256SUMS'],cwd=target,check=True)
need(frozen_r4()==(frozen,p) and sha(target/'release-index.json')==p['index'],'packet readback')
kit_sha=sha(target/'SHA256SUMS')
entries={}
for folder in sessions:
    for f in folder.iterdir():
        if f.is_file() and not f.name.startswith('.'):entries[f]=sha(f)
for f in [out/'dry-run.json',out/'isolation.json',*target.iterdir()]:
    if f.is_file():entries[f]=sha(f)
for script in ('core06_r4_package.py','f18_slotr4freeze.py','f18_slotr4check.py','core06_guest.py',
               'core06_guest.sh','f18_slotr4indexkit.py','f18_queue.py','roadmap_progress.py'):
    entries[scripts/script]=sha(scripts/script)
manifest=out/'evidence.sha256'
write(manifest,''.join(f'{entries[f]}  {f}\n' for f in sorted(entries)))
report=out/'Verified-results.md'
lines=['# ZunoOS Managed Alpha 1.3.19 R4','',
    '## CORE-06 · Package verification before signing','',
    'Both offline QEMU guests verified their own installer and signed update, four shared files and the same release index. '
    'Together they read all eight indexed artifacts. The detached index signature is pending.','',
    'The [isolation log](isolation.json) covers attempts before the signing kit. Excluded attempts — '+(', '.join(excluded) or 'none')+'.','',
    '| Stage | Start (IST) | End (IST) | Samples | Overlaps detected |',
    '| --- | --- | --- | ---: | ---: |']
for run,folder in zip(serial,sessions):
    lines.append(f"| [{folder.name}]({(folder/'serial.json').as_uri()}) | {run['start'][:19]} | {run['end'][:19]} | {run['samples']} | {len(run['collisions'])} |")
lines+=['','Each guest used two vCPUs and 768 MiB of RAM with no external network. The checker booted from a disposable snapshot. '
        'Both guests verified the enrolled bootstrap certificate and revocation list. The rescue disk was attached read-only. '
        'C2ROOT and C2PAYLOAD were unmounted and each completed all five e2fsck passes.','']
for f,cpu,label in zip(sessions[1:],('arm64','amd64'),('ARM64 (HVF)','x86-64 (TCG)')):
    lines.append(f"- [{label} serial transcript]({(f/(cpu+'.serial.log')).as_uri()})")
lines+=['','The package uses the tested slot A 1.3.10 templates with the bounded updater, pre-mount SquashFS checks and new rescue signatures. '
        'The signed slot B 1.3.19 updates match the signed R3 inventory byte for byte. Both rescue signatures passed and each rejected swapped and altered pins. '
        'Installation, rollback and retry were tested earlier on these media. This run checked the packaged files.','',
    'The boot verifier is specific to this pair of roots. The ARM64 kernel uses gzip. Previous ARM64 firmware and serial diagnostics remain open.','']
for step in p['audits']:
    folder=good('slotr4'+step,'both')
    lines.append(f"- [Earlier {step} evidence]({(folder/'Verified-results.md').as_uri()})")
lines+=['','## Offline handoff','',
    f"- [Seagate package]({package.as_uri()})",
    f"- [Release index]({index.as_uri()}) SHA-256 `{p['index']}`",
    f"- Package SHA256SUMS digest `{p['checksums']}`",
    f"- [HD2 signing kit]({target.as_uri()}) SHA256SUMS digest `{kit_sha}`",
    f"- [Evidence hashes]({manifest.as_uri()})",
    f"- [Signer refusal results]({(out/'dry-run.json').as_uri()})",'',
    'The public kit passed checksum verification before and after transfer. A wrong digest, altered index and absent custody each stopped the signer without a CMS. '
    'These checks used a temporary missing key path. No production private key was accessed.','',
    'Owner signing, guest CMS verification and refusal of a modified signed index remain pending. '
    'The queue records the final kit stage in serial.json beside this report. Physical ARM64 and Beta admission remain open. Nothing was published or deployed.','']
write(report,'\n'.join(lines))
package_receipt(arch=arch,index=p['index'],checksums=p['checksums'],kit_manifest=kit_sha,path=str(target),
                report=sha(report),evidence=sha(manifest),jobs=[f.name for f in sessions],excluded=excluded,dry_run=sha(out/'dry-run.json'))
print('Public packet ready',p['index'],kit_sha)
