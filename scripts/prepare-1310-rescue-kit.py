"""Bind the two rescue signing inputs to cold-booted 1.3.10 templates."""
import argparse
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile

here = Path(__file__).resolve().parent
helpers = runpy.run_path(str(here/'prepare-1310-admission-rescue.py'))
root = helpers['evidence']
sha = helpers['digest']
public = helpers['public']
require = helpers['require']
ssl = helpers['ssl']


def publish(amd64, arm64):
    require(sha(public/'enrollment.txt') == helpers['enrollment'], 'Enrollment changed')
    kit = root/'Offline-Signing'
    require(not kit.exists(), 'Kit exists')
    pins = json.loads((root.parents[1]/'releases/A3.3-alpha-production-enrollment-r1/enrollment-record.json').read_bytes())
    with tempfile.TemporaryDirectory(dir=root) as work:
        stage = Path(work)/'packet'
        stage.mkdir()
        request = dict(channel='managed-alpha',purpose='managed-alpha-qemu-1.3.10-rescue',
                       scope='Offline QEMU rescue only. Both A and B carry signed 1.3.10. Internal evaluation.',
                       enrollment_manifest_sha256=helpers['enrollment'],
                       leaf_der_sha256={'rescue':pins['certificate_pins']['rescue']['leaf_der_sha256']},
                       inputs={})
        for arch, attempt in [('amd64',amd64),('arm64',arm64)]:
            case = root/arch/f'run-{attempt}'
            proof = json.loads((case/'verification.json').read_bytes())
            require(proof['version']=='1.3.10' and proof['architecture']==arch and
                    proof['both_slot_roots_verified'] and proof['unsigned_provision_refused'], 'Preparation checks')
            require(sha(case/'assembly.log')==proof['assembly_log_sha256'] and
                    sha(case/'cold-boot.log')==proof['cold_log_sha256'], 'QEMU logs changed')
            require(sha(Path(proof['overlay']))==proof['overlay_sha256'], 'Staged rescue changed')
            name = arch+'-rescue-template-pin.txt'
            shutil.copy2(case/'rescue-template-pin.txt',stage/name)
            require((stage/name).read_text()==f"ZUNO_RESCUE_PIN_V1\n{arch} {proof['rescue_template_sha256']}\n",'Pin mismatch')
            previous = helpers['old']/arch
            verify = [ssl,'cms','-verify','-inform','DER','-binary','-nointern','-certfile',public/'rescue/leaf.pem',
                      '-CAfile',public/'rescue/ca.pem','-purpose','any','-in',previous/'rescue-template-pin.cms','-content']
            subprocess.run(verify+[previous/'rescue-template-pin.txt'],check=True,capture_output=True)
            require(subprocess.run(verify+[stage/name],capture_output=True).returncode!=0,'Old signature accepted for new pin')
            request['inputs'][name]=sha(stage/name)
        shutil.copy2(public/'enrollment.txt',stage/'enrollment.txt')
        shutil.copy2(here/'sign-managed-alpha-offline.py',stage/'sign-managed-alpha-offline.py')
        (stage/'signing-request.json').write_text(json.dumps(request,indent=2)+'\n')
        fingerprint = sha(stage/'signing-request.json')
        launcher = stage/'sign-offline.sh'
        launcher.write_text("""#!/bin/sh
set -eu
test "$#" = 1 || { echo 'Supply the independently reviewed request SHA-256.' >&2; exit 2; }
cd "$(dirname "$0")"
/usr/bin/shasum -a 256 --quiet -c SHA256SUMS
exec /opt/homebrew/bin/python3 sign-managed-alpha-offline.py --packet . --enrollment enrollment.txt --custody "/Volumes/ZunoOS Keys/ZunoOS-Alpha" --output "../public-signatures" --expected-request-sha256 "$1" --openssl /opt/homebrew/opt/openssl@3/bin/openssl
""")
        launcher.chmod(0o700)
        subprocess.run(['/bin/sh','-n',launcher],check=True)
        sums = ''.join(f'{sha(p)}  {p.name}\n' for p in sorted(stage.iterdir()))
        (stage/'SHA256SUMS').write_text(sums)
        stage.rename(kit)
    subprocess.run(['/usr/bin/shasum','-a','256','--quiet','-c','SHA256SUMS'],cwd=kit,check=True)
    print(fingerprint)


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for arch in ['amd64','arm64']:
        p.add_argument(arch,type=int)
    publish(**vars(p.parse_args()))
