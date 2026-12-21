"""Publish four revision-bound signing inputs after checking the R3 preflight results."""
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
helpers = runpy.run_path(str(HERE/'publish-rc2-signing-kit.py'))
sha, load, require = (helpers[key] for key in ('sha','load','require'))
hd2 = helpers['HD2']
build = hd2/'build/managed-alpha-rc2-r3'
releases = hd2/'releases'
kit = releases/'Managed-Alpha-1.3.1-QEMU-RC2-R3-Offline-Signing'
prior = releases/'Managed-Alpha-1.3.1-QEMU-RC2-R2-Offline-Signing'
public = hd2/'managed-alpha-rc2-r3-public-signatures'
prior_sha = 'aaff109a321c5b63c5e70e9c04c13f402ae34001ad7e9d70fa9b025ca458796b'


def publish():
    require(not kit.exists() and not public.exists(), 'The R3 kit or public output already exists')
    require(sha(prior/'signing-request.json') == prior_sha, 'Previous request differs')
    enrollment, pins = helpers['trusted_enrollment']()
    request = {'channel':'managed-alpha','purpose':'managed-alpha-qemu-candidate',
               'scope':'ZunoOS Managed Alpha 1.3.1 QEMU RC2 revision 3, high-density display fix',
               'supersedes_request_sha256':prior_sha,'enrollment_manifest_sha256':enrollment,
               'leaf_der_sha256':pins,'inputs':{}}
    report = {'candidate':'managed-alpha-1-3-1-qemu-rc2-r3','architectures':{},
              'signed_installation':'awaiting production CMS','signed_rescue':'awaiting production CMS',
              'signed_desktop':'awaiting production CMS','physical_arm64':'pending'}
    with tempfile.TemporaryDirectory(prefix='.offline-kit-',dir=build) as temp:
        stage = Path(temp)/'packet'
        stage.mkdir(mode=0o700)
        for arch in ('amd64','arm64'):
            work = build/arch
            root = work/'managed-alpha.squashfs'
            root_sha = sha(root)
            rescue_dir = build/'rescue-preflight'/arch
            screen_dir = work/'desktop-preflight'
            rescue = load(rescue_dir/'unsigned-rescue.json')
            desktop = load(screen_dir/'preflight.json')
            size = root.stat().st_size
            require(desktop['architecture'] == rescue['architecture'] == arch and
                    desktop['revision'] == rescue['revision'] == 'r3' and
                    desktop['root_sha256'] == root_sha == (work/'expected-root.txt').read_text().split()[0] and
                    desktop['scale'] == 2 and desktop['screen_sha256'] == sha(screen_dir/'scaled-settings.png') and
                    desktop['serial_sha256'] == sha(screen_dir/'desktop.serial.log'), 'Desktop preflight mismatch')
            require(rescue['readonly'] and rescue['unsigned_provisioning'] == 'refused' and
                    rescue['image_sha256'] == sha(work/'managed-rescue-signing-pending.img') and
                    rescue['template_slot_version'] == '1.3.1' and
                    rescue['serial_sha256'] == sha(rescue_dir/'unsigned-rescue.serial.log'), 'Rescue preflight mismatch')
            slots = load(work/'template-verification.json')
            require(slots == {slot:{'root_sha256':root_sha,'root_bytes':size,'unused_tail_zero':True}
                              for slot in ('ordinary-a','ordinary-b')}, 'Template root mismatch')
            require((work/'rescue-template-pin.txt').read_text() ==
                    f"ZUNO_RESCUE_PIN_V1\n{arch} {rescue['template_sha256']}\n",'Template pin mismatch')
            require({'version=1.3.1','format=verity','filename=rootfs.squashfs',f'size={size}',
                     f'compatible=zunoos-managed-alpha-{arch}-update',f'sha256={root_sha}'} <=
                    set((work/'update-manifest.raucm').read_text().splitlines()), 'RAUC manifest mismatch')
            log = (work/'build.log').read_text()
            require(f'ALPHA_RC2_SIGNING_INPUTS_READY {arch}' in log and 'ALPHA_BUILD_STATUS_0' in log,
                    'Missing successful compiler exit')
            for name in ('update-manifest.raucm','rescue-template-pin.txt'):
                dest = stage/f'{arch}-{name}'
                shutil.copy2(work/name,dest)
                digest = sha(dest)
                require(digest == sha(work/name) and digest != sha(prior/dest.name),'Signing input mismatch')
                request['inputs'][dest.name] = digest
            result = {'desktop':desktop,'rescue':rescue,'slots':slots,
                      'construction_bundle_sha256':sha(work/'construction.raucb'),'root_bytes':size}
            report['architectures'][arch] = result
        # The R2 keys remain trusted. Its signatures must still fail to
        # authenticate this revision's different manifests and rescue pins.
        for arch in ('amd64','arm64'):
            for role, name in (('update','update-manifest.raucm'),('rescue','rescue-template-pin.txt')):
                chain = hd2/'build/a33-managed-alpha-r1/public'/role
                signature = hd2/'managed-alpha-rc2-r2-public-signatures'/f'{arch}-{role}.cms'
                command = [helpers['OPENSSL'],'cms','-verify','-binary','-inform','DER','-nointern',
                           '-CAfile',chain/'ca.pem','-certfile',chain/'leaf.pem','-purpose','any',
                           '-in',signature]
                prior_input = prior/f'{arch}-{name}'
                current = stage/prior_input.name
                def verify(content):
                    args = command + (['-content',content] if role == 'rescue' else [])
                    return subprocess.run(args,capture_output=True)
                original = verify(prior_input)
                require(original.returncode == 0 and original.stdout == prior_input.read_bytes(),
                        'R2 signature control failed')
                replay = verify(current)
                require(replay.returncode != 0 or replay.stdout != current.read_bytes(),
                        'R2 signature accepted for R3')
        report['prior_signatures_rejected_for_new_inputs'] = 4
        signer = 'sign-managed-alpha-offline.py'
        require(sha(HERE/signer) == sha(prior/signer), 'Offline signer differs from preceding kit')
        shutil.copy2(HERE/signer,stage/signer)
        (stage/'signing-request.json').write_text(json.dumps(request,indent=2)+'\n')
        fingerprint = sha(stage/'signing-request.json')
        report['request_sha256'] = fingerprint
        (stage/'verified-results.json').write_text(json.dumps(report,indent=2)+'\n')
        (stage/'Offline-Signing-Instructions.txt').write_text(helpers['instructions'](
            fingerprint, kit, public, ' revision 3 (display fix)'))
        # The operator supplies the independently returned request fingerprint.
        launcher = stage/'sign-offline.sh'
        launcher.write_text(f'''#!/bin/sh
set -eu
if [ "$#" -ne 1 ]; then
    echo "Supply the reviewed revision 3 signing request SHA-256." >&2
    exit 2
fi
cd "{kit}"
/usr/bin/shasum -a 256 --quiet -c SHA256SUMS
exec /opt/homebrew/bin/python3 sign-managed-alpha-offline.py --packet . \
    --custody "/Volumes/ZunoOS Keys/ZunoOS-Alpha" \
    --enrollment "{helpers['ENROLLMENT_PATH']}" \
    --output "{public}" --expected-request-sha256 "$1" \
    --openssl /opt/homebrew/opt/openssl@3/bin/openssl
''')
        launcher.chmod(0o700)
        subprocess.run(['/bin/sh','-n',launcher],check=True)
        files = sorted(stage.iterdir())
        (stage/'SHA256SUMS').write_text(''.join(f'{sha(p)}  {p.name}\n' for p in files))
        subprocess.run(['/usr/bin/shasum','-a','256','--quiet','-c','SHA256SUMS'],cwd=stage,check=True)
        stage.rename(kit)
    subprocess.run(['/usr/bin/shasum','-a','256','--quiet','-c','SHA256SUMS'],cwd=kit,check=True)
    print(fingerprint,kit)


if __name__ == '__main__':
    publish()
