"""Prepare a public-only signing packet after independent package validation."""
from core06_r2 import *
package=r2
evidence=other/'Rescue-1.3.19-R2'
need(evidence.resolve()==evidence,'offline packet path')
evidence.mkdir(exist_ok=True)
import shlex
frozen=good('slotrbfreeze','both')
p=read(frozen/'verified.json')
index=package/'release-index.json'
need(sha(index)==p['index'] and sha(package/'SHA256SUMS')==p['checksums'],'pinned package')
for a in arches:
    folder=good('slotrbcheck',a)
    v=read(folder/'verified.json')
    need(v['index']==p['index'] and v['serial_sha256']==sha(folder/(a+'.serial.log')) and
         v['ext4']==['C2ROOT','C2PAYLOAD'] and v['artifact_readback'] and v['phase']=='preflight','guest validation')
need(not (package/'release-index.cms').exists() and not (evidence/'release-index.cms').exists(),'unsigned only')
old=oldkit/'sign-managed-alpha-rc1-index-offline.py'
need(sha(old)=='a3ced7d2251473e7300521627d5d45a4485ab9ae03aa23a2452f3aba00a4df5d','reviewed signer source')
signer=old.read_text()
signer=signer[:signer.index('CANDIDATES =')]+"""CANDIDATES = {
    '1319-r2': ('managed-alpha-1-3-19-qemu-r2', '1.3.19', 'recovery binding revision 2', 'SIGN-1319-R2'),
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
exec /opt/homebrew/bin/python3 -IB {name} --candidate 1319-r2 --index release-index.json --enrollment {shlex.quote(str(trust))} --custody '/Volumes/ZunoOS Keys/ZunoOS-Alpha' --output {shlex.quote(str(cms))} --expected-index-sha256 "$1" --expected-enrollment-sha256 {enrollment}
"""
instructions=f"""ZunoOS Managed Alpha 1.3.19 QEMU revision 2
Private offline signing of the release index

This single bootstrap signature binds the two rebuilt rescue images, the existing
signed update bundles and the supporting records. Signing does not publish the package.
The 1.3.10 installation templates and their rescue signatures remain unchanged.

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

Only after checking the displayed digest, confirm with SIGN-1319-R2.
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
        proc=subprocess.run([sys.executable,'-IB',kit/name,'--candidate','1319-r2','--index',path,
           '--enrollment',trust,'--custody',tmp/'absent','--output',tmp/'none.cms',
           '--expected-index-sha256',requested,'--expected-enrollment-sha256',enrollment],
           stdin=subprocess.DEVNULL,capture_output=True,text=True)
        need(proc.returncode!=0 and why in proc.stderr and not (tmp/'none.cms').exists(),(case,proc.stderr))
        responses[case]=proc.stderr.splitlines()[-1]
    write(out/'dry-run.json',responses)
kit.rename(target)
subprocess.run(['/usr/bin/shasum','-a','256','-c','SHA256SUMS'],cwd=target,check=True)
write(out/'verified.json',dict(index=p['index'],kit_manifest=sha(target/'SHA256SUMS'),cms='pending',path=str(target)))
print('Public packet ready',p['index'],sha(target/'SHA256SUMS'))
