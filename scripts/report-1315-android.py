"""Bind Android candidate test evidence to both update manifests before handoff."""
import configparser
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys

scripts = Path(__file__).resolve().parent
check = runpy.run_path(str(scripts/'check-1315-android.py'))
candidate = check['candidate']
out, sha, require = (candidate[k] for k in ('reports','sha','require'))
kit = out/'Offline-Signing'


def verify_public_packet(kit=kit, purpose='managed-alpha-qemu-android-registration-update'):
    request = json.loads((kit/'signing-request.json').read_bytes())
    digest = sha(kit/'signing-request.json')
    require(request['purpose']==purpose and
            set(request['leaf_der_sha256'])=={'update'} and
            set(request['inputs'])=={'amd64-update-manifest.raucm','arm64-update-manifest.raucm'}, 'Scope')
    subprocess.run(['shasum','-a','256','--quiet','-c','SHA256SUMS'],cwd=kit,check=True)
    trust = scripts.parent/'build/a33-managed-alpha-r1/public/update'
    subprocess.run(['/opt/homebrew/opt/openssl@3/bin/openssl','verify','-x509_strict','-check_ss_sig','-crl_check',
                    '-trusted',trust/'ca.pem','-CRLfile',trust/'crl.pem',trust/'leaf.pem'],check=True)
    runpy.run_path(str(scripts/'report-1313-backup-candidate.py'))['rehearse_refusal'](kit,digest)
    return request,digest


def main():
    os.umask(0o077)
    request,digest = verify_public_packet()
    tests = [subprocess.check_output([sys.executable,scripts/name],text=True)
             for name in ('test-apk-registration.py','test-android-install-readiness.py')]
    (out/'local-checks.txt').write_text(''.join(tests))
    lines = ['ZunoOS Managed Alpha 1.3.15  |  Android registration and startup',
             '12 December 2026  |  QEMU candidate before offline signing','',
             'Each VM used four vCPUs and 4096 MiB RAM. Each ran a separate child disk',
             'of the candidate on B, with the Notepad 3.0.6 APK in Files, a local',
             'read-only Android pack and no preinstalled Notepad icon. The parent',
             'came from a signed 1.3.14 installation. No signed update was applied.',
             'The test opened the APK, installed it, launched the new icon in tablet',
             'layout, saved a note and shut down. A new QEMU process booted that',
             'saved disk, launched from the icon and read the note in the content',
             'pane. Both boots had to report healthy B, version 1.3.15, and power off.',
             '', 'Guest log intervals in seconds',
             'Ready and registered start at the install worker. Cold open starts at',
             'the launch worker after reboot and ends at the tablet launch marker.',
             'These intervals exclude desktop login and are not hardware benchmarks.',
             '']
    for arch,labels in [('amd64',['fresh-2','parallel-2','parallel-1']),('arm64',['fresh-1'])]:
        top = out/arch
        base,part = candidate['source_info'](arch)
        spec = configparser.ConfigParser()
        manifest = top/'update-manifest.raucm'
        spec.read(manifest)
        image = spec['image.rootfs']
        audit = json.loads((top/'bundle-audit/verified.json').read_bytes())
        name = arch+'-update-manifest.raucm'
        require(request['inputs'][name]==sha(kit/name)==sha(manifest)==audit['manifest_sha256'] and
                image['sha256']==audit['image_sha256']==sha(top/'root.squashfs') and
                (top/'root.squashfs').stat().st_size==int(image['size']) and
                spec['update']['version']=='1.3.15' and spec['update']['compatible']==f'zunoos-managed-alpha-{arch}-update'
                and sha(top/'construction.raucb')==audit['bundle_sha256'],'Manifest and packed bytes')
        buildlog = (top/'assemble/assembly.log').read_text(errors='replace')
        require('ASSEMBLY_OK' in buildlog and 'ASSEMBLY_FAILED' not in buildlog, 'Assembly')
        for helper in ('android-app','start-android-settings'):
            require(sha(scripts.parent/'config/app-profiles'/helper)+'  merged/usr/lib/zunoos/'+helper in buildlog,helper)
        lines.append(arch)
        windows = []
        for label in labels:
            record = json.loads((top/(label+'.json')).read_bytes())
            cold = top/record['cold_label']
            require(record['root']['prefix_sha256']==image['sha256'], 'Booted root')
            check['gate']['retention']['visible'](cold/'opened.png',record['note'],(345,120,997,235))
            install = check['check_boot'](top/label/'boot.log',arch,True)
            opened = check['check_boot'](cold/'boot.log',arch,False)
            require(install==record['install'] and opened==record['cold'],'Log timing')
            windows.append(record['workflow'])
            lines.append(f"  {label}  ready {install['ready_s']:.3f}  registered {install['installed_s']:.3f}  cold open {opened['open_s']:.3f}")
            lines.append(f"  Reopened “{record['note']}” in {record['cold_label']}/opened.png")
        if len(windows)>1:
            overlap = min(w['end'] for w in windows[:2])-max(w['start'] for w in windows[:2])
            require(overlap>0,'Concurrent workflows')
            lines.append(f'  Overlap in fresh-2 and parallel-2 install-through-save workflows {overlap:.1f} seconds')
        lines.extend(['  Root bytes  '+image['size'],'  Root SHA-256  '+image['sha256'],
                      '  Manifest SHA-256  '+sha(manifest),'  Source B partition SHA-256  '+part,''])
    failure = (out/'amd64/fresh-1/boot.log').read_text(errors='replace')
    require('Kernel panic - not syncing:' in failure and 'ttwu_do_activate' in failure and
            'ZUNO_APK_RUNTIME_READY task=install' not in failure, 'Retained failure evidence')
    lines.extend(['Open issue   One additional x86-64 attempt failed.',
                  'amd64/fresh-1/boot.log records an int3 exception in ttwu_do_activate',
                  'and a fatal interrupt at guest time 118 s, before installer readiness.',
                  'The VM restarted at the disk prompt and was stopped. This is a failed',
                  'boot. The cause remains unresolved and is separate from a service',
                  'deadline. The harness now flags this condition immediately. The later',
                  'runs use independent copies of the same candidate. No kernel change',
                  'is included. Do not treat passing retries as full Beta clearance.', '',
                  'The x86-64 QEMU installer waits for unlocked Android user 0, the package,',
                  'window and Waydroid services, the active user and a working package lookup.',
                  'It no longer waits for global broadcast idle. The 720-second deadline remains.',
                  'The earlier logs did not establish which wait stalled. These runs cover',
                  'the tested load only. ARM64 used its existing Android readiness path.',
                  'On both architectures registration checks the installed APK hash and',
                  'launcher activity even when the install acknowledgement is missing.',
                  'Local tests simulated transient and invalid responses. See local-checks.txt.',
                  '', 'The signed 1.3.14 rescue guests verified the candidate verity trees',
                  'and packed roots. The post-boot B root hashes match the signing inputs.',
                  'The public update certificate and kit checksums passed. An isolated',
                  'rehearsal cancelled before signing and refused a changed manifest.',
                  'No production key was used. Construction signatures are temporary.',
                  '', 'Request SHA-256  '+digest, 'Kit list SHA-256  '+sha(kit/'SHA256SUMS'),
                  'Large artifacts  '+str(candidate['bulk']),
                  'Pending  Offline signing, signed update and rollback, physical ARM64.'])
    (out/'Verified-results.txt').write_text('\n'.join(lines)+'\n')
    sums = out/'Evidence-SHA256SUMS'
    paths = sorted(p for p in out.rglob('*') if not p.is_symlink() and p.is_file() and p!=sums
                   and p.name!='.DS_Store' and 'public-signatures' not in p.parts)
    sums.write_text(''.join(f'{sha(p)}  {p.relative_to(out)}\n' for p in paths))
    subprocess.run(['shasum','-a','256','--quiet','-c',sums.name],cwd=out,check=True)
    print(len(paths),'files verified',sha(sums))


if __name__=='__main__':
    main()
