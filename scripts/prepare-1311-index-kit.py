"""Publish the owner's offline index kit only after both QEMU preflights pass."""
import argparse
from pathlib import Path
import json
import runpy
import shlex
import shutil
import subprocess
import tempfile

scripts=Path(__file__).resolve().parent
check_cms=runpy.run_path(str(scripts/'verify-managed-alpha-release.py'))['check_index_bytes']
openssl='/opt/homebrew/opt/openssl@3/bin/openssl'
python='/opt/homebrew/bin/python3'


def publish(target='1311-r1'):
    picker=target in ('1312-r1','1312-r2','1313-r1','1314-r1','1316-r1')
    module={'1311-r1':'prepare-storage-release-1311.py','1312-r1':'package-managed-alpha-1312.py',
            '1312-r2':'package-picker-installer-1312.py','1313-r1':'package-managed-alpha-1313.py',
            '1314-r1':'package-managed-alpha-1314.py','1316-r1':'package-managed-alpha-1316.py'}[target]
    release=runpy.run_path(str(scripts/module))
    package,evidence,trust,enrollment,sha,require=(release[k] for k in ('package','evidence','trust','enrollment','sha','require'))
    candidate=release['candidate'] if picker else 'managed-alpha-1-3-11-qemu-storage-r1'
    marker='ZUNO_'+target.upper().replace('-','_')
    version={'1311':'1.3.11','1312':'1.3.12','1313':'1.3.13','1314':'1.3.14','1316':'1.3.16'}[target.split('-')[0]]
    title=f'{version} QEMU release package revision {target[-1]}' if picker else '1.3.11 QEMU storage revision 1'
    confirmation={'1311-r1':'SIGN-1311','1312-r1':'SIGN-1312','1312-r2':'SIGN-1312-R2','1313-r1':'SIGN-1313','1314-r1':'SIGN-1314','1316-r1':'SIGN-1316'}[target]
    index=package/'release-index.json'
    fingerprint=sha(index)
    doc=json.loads(index.read_bytes())
    require(doc['candidate']==candidate and doc['enrollment_sha256']==enrollment,index)
    proof=json.loads((evidence/'preflight/verification.json').read_bytes())
    require(proof['index_sha256']==fingerprint and proof['phase']=='preflight' and proof['signature_sha256'] is None,proof)
    require([r['arch'] for r in proof['targets']]==list(release['arches']),proof)
    for r in proof['targets']:
        arch=r['arch']
        log=evidence/'preflight'/f'{arch}.serial.log'
        require(sha(log)==r['serial_sha256'],log)
        lines=set(log.read_bytes().splitlines())
        required=[row['path']+': OK' for row in doc['artifacts'] if row['arch'] in (arch,'all')]
        required += ['release-index.json: OK',marker+'_WAITING_FOR_PRODUCTION_SIGNATURE '+arch,
                     marker+'_CONTENT_VERIFIED '+arch+' preflight','ZUNO_RC1_EXIT=0']
        require(all(s.encode() in lines for s in required),log)
    # The prior index signature must still authenticate its own file and refuse this candidate.
    prior=release['build'].parent/'releases/Managed-Alpha-1.3.1-QEMU-RC2-R2-Signed-Index-Verified'
    if picker:
        prior=release['previous']
    cms=(prior/'release-index.cms').read_bytes()
    check_cms(openssl,(prior/'release-index.json').read_bytes(),cms,trust,enrollment)
    try:
        check_cms(openssl,index.read_bytes(),cms,trust,enrollment)
    except ValueError as error:
        require(str(error)=='OpenSSL cms verification failed',error)
    else:
        raise ValueError('Old signature accepted on the new index')
    kit=evidence/'Offline-Signing'
    output=evidence/'release-index.cms'
    require(not kit.exists() and not output.exists(),kit)
    with tempfile.TemporaryDirectory(dir=evidence) as tmp:
        stage=Path(tmp)/kit.name
        stage.mkdir()
        shutil.copyfile(index,stage/index.name)
        filenames=['sign-managed-alpha-rc1-index-offline.py','verify-managed-alpha-release.py']
        for name in filenames:
            shutil.copyfile(scripts/name,stage/name)
        wrapper=stage/'sign-offline.sh'
        wrapper.write_text(f'''#!/bin/sh
set -eu
umask 077
test "$#" -eq 1 || {{ echo 'Supply the reviewed index SHA-256.' >&2; exit 2; }}
cd "$(dirname "$0")"
/usr/bin/shasum -a 256 --quiet -c SHA256SUMS
exec {python} sign-managed-alpha-rc1-index-offline.py --candidate {target} --index release-index.json --enrollment {shlex.quote(str(trust))} --custody "/Volumes/ZunoOS Keys/ZunoOS-Alpha" --output {shlex.quote(str(output))} --expected-index-sha256 "$1" --expected-enrollment-sha256 {enrollment}
''')
        wrapper.chmod(0o500)
        installer_description = ('the picker-enabled rescue installer from 1.3.12 revision 2'
                                 if target in ('1313-r1','1314-r1','1316-r1') else 'the revised installer and rescue disk')
        (stage/'Instructions.txt').write_text(f'''ZunoOS Managed Alpha {title}
Offline release-index signing

The index binds {installer_description} for each architecture
and its signed {version} update. The installer provisions 1.3.10. Both the
factory and desktop storage profiles use the same media. This is an internal
QEMU candidate. Physical ARM64 testing and Beta admission are pending.

Disconnect the signing Mac from the network, keep HD2 connected and mount
the encrypted ZunoOS Keys volume. In Terminal run

cd {shlex.quote(str(kit))}
sh sign-offline.sh {fingerprint}

Compare the displayed index hash with the independently supplied digest.
Enter {confirmation} at confirmation. Enter the bootstrap leaf passphrase (#6)
at the hidden Terminal prompt. The only output to return is the public CMS

{output}

Eject ZunoOS Keys before reconnecting. Report the public signature SHA-256.
''')
        # Verify the new candidate selection and digest refusal without opening custody.
        res=subprocess.run([python,str(stage/filenames[0]),'--candidate',target,'--index',str(stage/index.name),
            '--enrollment',str(trust),'--custody',str(stage/'no-custody'),'--output',str(stage/'unused.cms'),
            '--expected-index-sha256','0'*64,'--expected-enrollment-sha256',enrollment],capture_output=True)
        require(res.returncode!=0 and b'differs from the reviewed hash' in res.stderr and not (stage/'unused.cms').exists(),res.stderr)
        subprocess.run(['/bin/sh','-n',wrapper],check=True)
        (stage/'SHA256SUMS').write_text(''.join(f'{sha(p)}  {p.name}\n' for p in sorted(stage.iterdir())))
        subprocess.run(['/usr/bin/shasum','-a','256','--quiet','-c','SHA256SUMS'],cwd=stage,check=True)
        stage.rename(kit)
    if picker:
        return fingerprint,sha(kit/'SHA256SUMS')
    (evidence/'Pre-signing-results.txt').write_text(f'''ZunoOS Managed Alpha {title}
Both standalone rescue images matched their qualified backing chains sector
for sector. Each booted read-only in native-architecture QEMU, checked the
three revised installer and rescue executables and verified the embedded
signed template pin. Both 1.3.11 update bundles matched the previously
authenticated artifacts. The storage, retention and rollback evidence
checksum inventories were rechecked. A separate network-disabled QEMU guest
for each architecture validated the bootstrap certificate and revocation
list, the index digest, its two media files and shared support files.
Together these checks covered {len(doc['artifacts'])} indexed artifacts.
The previous index CMS passed on its original index and failed on this one.
The offline signer rejected an incorrect digest before accessing custody.

Index SHA-256    {fingerprint}
Kit SHA256SUMS   {sha(kit/'SHA256SUMS')}
Media package    {package}
Offline kit      {kit}

The owner's bootstrap CMS and signed-index checks are pending. Factory and
desktop installations start on 1.3.10. The included update installs 1.3.11.
Internal QEMU qualification only. Physical ARM64 testing remains pending.
''')
    print(fingerprint,sha(kit/'SHA256SUMS'),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument("--candidate",choices=("1311-r1","1312-r1","1312-r2","1313-r1","1314-r1","1316-r1"),default="1311-r1")
    publish(parser.parse_args().candidate)
