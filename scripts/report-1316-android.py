"""Check the 1.3.16 candidate, Android workflows and public signing packet together."""
import configparser
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys

scripts = Path(__file__).resolve().parent
check = runpy.run_path(str(scripts/'check-1316-android.py'))
candidate = check['candidate']
out, bulk, sha, require, version = (candidate[k] for k in ('reports','bulk','sha','require','version'))
kit = out/'Offline-Signing'
verify_packet = runpy.run_path(str(scripts/'report-1315-android.py'))['verify_public_packet']


def read(path):
    return json.loads(path.read_bytes())


def review(arch, request):
    top = out/arch
    base, source_partition = candidate['source_info'](arch)
    manifest = top/'update-manifest.raucm'
    spec = configparser.ConfigParser()
    spec.read(manifest)
    image = spec['image.rootfs']
    audit = read(top/'bundle-audit/verified.json')
    name = arch+'-update-manifest.raucm'
    require(request['inputs'][name]==sha(kit/name)==sha(manifest)==audit['manifest_sha256'] and
            image['sha256']==audit['image_sha256']==sha(top/'root.squashfs') and
            spec['bundle']['verity-hash']==audit['verity_root'] and
            (top/'root.squashfs').stat().st_size==int(image['size']) and
            spec['update']['version']==version and spec['update']['compatible']==f'zunoos-managed-alpha-{arch}-update'
            and sha(top/'construction.raucb')==audit['bundle_sha256'],'Manifest and packed bytes')
    prior = configparser.ConfigParser()
    prior.read(candidate['prev']['reports']/arch/'update-manifest.raucm')
    delta = int(image['size'])-prior.getint('image.rootfs','size')
    buildlog = (top/'assemble/assembly.log').read_text(errors='replace')
    require('ASSEMBLY_OK' in buildlog and 'ASSEMBLY_FAILED' not in buildlog, 'Assembly')
    for helper in ('android-app','start-android-settings'):
        require(sha(scripts.parent/'config/app-profiles'/helper)+'  merged/usr/lib/zunoos/'+helper in buildlog,helper)
    note = 'maple river '+('east' if arch=='arm64' else 'west')
    accel = 'tcg' if arch=='amd64' else 'hvf'
    lines = [arch+'  |  '+accel.upper()+'  |  '+note]
    rescue_log = (top/'bundle-audit/boot.log').read_text(errors='replace')
    require(all(marker in rescue_log for marker in ('CANDIDATE_VERITY_OK','rootfs.squashfs: OK',
            'ZUNO_RESCUE_READY arch='+arch,'reboot: Power down')), 'Incomplete rescue run')
    require((out/'artifacts').resolve(strict=True)==bulk and
            (top/'construction.raucb').resolve(strict=True).is_relative_to(bulk/arch),'Artifact location')
    intervals = []
    lag = 0
    partitions = set()
    labels = ['primary','repeat']
    expected = {label+suffix for label in labels for suffix in ('','-cold')}
    expected.add('repeat-cold-2')
    if arch == 'amd64':
        expected.add('repeat-cold-3')
        for attempt in ('repeat-cold','repeat-cold-2'):
            missed = top/attempt
            trace = (missed/'boot.log').read_text(errors='replace')
            require('HEALTHY slot=B version=1.3.16' in trace and 'ZUNO_INPUT_REPLY ok=1' in trace
                    and 'ZUNO_DESKTOP PAGE id=4' not in trace and 'ZUNO_APK_START' not in trace
                    and 'Kernel panic' not in trace and 'Oops:' not in trace and 'terminating on signal 15' in trace
                    and (missed/'checkpoint.png').is_file(), 'Unexpected interrupted attempt')
            require(read(missed/'qemu-profile.json')==read(top/'repeat-cold-3/qemu-profile.json'),
                    'Changed retry profile or parent')
    require({p.parent.name for p in top.glob('*/boot.log') if p.parent.name!='bundle-audit'}==expected,
            'Review extra or missing boot attempts before reporting')
    runs = [('primary','primary-cold','primary'),('repeat','repeat-cold-3' if arch=='amd64' else 'repeat-cold','repeat')]
    if arch=='arm64':
        runs.append(('repeat','repeat-cold-2','repeat-cold-2'))
    for label,cold,result in runs:
        record = read(top/(result+'.json'))
        log = (top/cold/'boot.log').read_text(errors='replace')
        pos = log.index('LOGIN_ACTIVE')
        for token in ('ZUNO_A22 FADE_IN_COMPLETE','ZUNO_M8 INPUT_KEYMAP','ZUNO_INPUT_REPLY ok=1',
                      'ZUNO_M8 DRAW','ZUNO_DESKTOP PAGE id=4','ZUNO_GUIDED APK_ICON'):
            pos = log.index(token,pos)+len(token)
        require((record['arch'],record['version'],record['slot'],record['note'],record['cold_label'])==
                (arch,version,'B',note,cold),'Recorded run identity')
        require(record['root']['prefix_sha256']==image['sha256'] and record['root']['bytes']==2**30,'Cold root')
        partitions.add(record['root']['partition_sha256'])
        for stage,parent in ((label,bulk/arch/'assemble/preview.qcow2'),(cold,bulk/arch/(label+'.qcow2'))):
            if label==result or stage==cold:
                lag += (top/stage/'boot.log').read_text(errors='replace').count('client bug:')
            profile = read(top/stage/'qemu-profile.json')
            require((profile['arch'],profile['vcpus'],profile['memory_mib'],profile['accel'],profile['parent'])==
                    (arch,4,4096,accel,str(parent)), 'QEMU profile or parent')
            require(not (bulk/arch/(stage+'.qcow2')).stat().st_mode & 0o222, 'Frozen checkpoint')
        candidate['gate']['retention']['visible'](top/cold/'opened.png',note,(345,120,997,235))
        install, opened = check['verify'](arch,label,False), check['verify'](arch,cold,True)
        require(install==record['install'] and opened==record['cold'],'Log timing')
        if label!=result:
            lines.append(f"  Extra cold reopen with pointer initialization {opened['open_s']:.2f}")
            continue
        intervals.append(read(top/label/'workflow.json'))
        lines.append(f"  {label}   ready {install['ready_s']:.2f}   registered {install['installed_s']:.2f}   cold open {opened['open_s']:.2f}")
    require(len(partitions)==1,'Different B partition hashes')
    if lag:
        lines.append(f'  {lag} compositor input warnings under concurrent load. See boot logs.')
    overlap = min(x['end'] for x in intervals)-max(x['start'] for x in intervals)
    lines.extend([f"  Install and save workflows overlapped for {max(0,overlap):.1f} host seconds",
                  '  Root bytes  '+image['size']+f'  (change from 1.3.15  {delta:+d} bytes)',
                  '  Root SHA-256  '+image['sha256'],'  Cold slot B partition SHA-256  '+partitions.pop(),
                  '  Manifest SHA-256  '+sha(manifest),'  Source partition SHA-256  '+source_partition,''])
    return lines


def main():
    os.umask(0o077)
    request,digest = verify_packet(kit,'managed-alpha-qemu-android-installer-update')
    require(sha(kit/'sign-managed-alpha-offline.py')==sha(scripts/'sign-managed-alpha-offline.py')
            and digest in (kit/'sign-offline.sh').read_text(),'Signing tools')
    require(digest=='fcec7b96b113863eb5da05b8a99dd4a7322756d853ca95c3197958485122e101' and
            sha(kit/'SHA256SUMS')=='1fadd5232887869132df2deff576a56310b0009213e8e843f8c357b31eca95ff',
            'Changed signing packet')
    tests = [subprocess.check_output([sys.executable,scripts/name],text=True)
             for name in ('test-1315-startup.py','test-apk-registration.py','test-android-install-readiness.py')]
    (out/'local-checks.txt').write_text(''.join(tests))
    lines = ['ZunoOS 1.3.16 Managed Alpha  |  Android installer candidate',
             '13 December 2026  |  QEMU before offline signing','',
             'Four fresh installs passed. Cold reopens passed twice on x86-64 and three times on ARM64.',
             'Nine of eleven desktop boots completed the workflow and clean shutdown.',
             'All eleven reported healthy B. Two x86-64 attempts stopped before launch.',
             'No panic, kernel oops, unexpected restart or Android timeout was observed.',
             'The earlier 1.3.15 x86-64 panic in ttwu_do_activate remains unresolved.',
             'One x86-64 boot reached the desktop but the first automated click',
             'did not open Apps. No Android launch occurred. The harness captured the',
             'desktop and stopped the VM. See amd64/repeat-cold/checkpoint.png.',
             'The next attempt waited for an input event without moving the pointer.',
             'It timed out before clicking. See amd64/repeat-cold-2. Moving over blank',
             'wallpaper first, waiting for input readiness and then clicking worked on',
             'both architectures. See amd64/repeat-cold-3 and arm64/repeat-cold-2.',
             'These runs used new children of the same saved disks.',
             'The cause of the missed click is unconfirmed. The timing change is in',
             'the test harness only. Weston also logged input lag under load.','',
             'This candidate changes the Android installer and version only. It contains',
             'no kernel fix. These runs do not clear the kernel issue for Beta.','',
             'Each fresh run used an independent child of the clean candidate, four',
             'vCPUs, 4096 MiB RAM and a read-only Android pack. The desktop installed',
             'Notepad 3.0.6 from Files, published its launcher icon, opened the app',
             'in tablet layout and saved a note. A separate QEMU process booted a',
             'child of each saved disk. The note had to be visible in the reading',
             'pane after opening from the launcher, without a new install request.','',
             'Each install sent one request and logged a successful return. The helper',
             'reads a bounded reply from a private runtime file to avoid waiting for',
             'a pipe held open by a descendant. Registration still checks the package',
             'hash and launcher activity. Local tests include an inherited descriptor,',
             'missing replies, invalid packages and replay of the earlier kernel fault.','',
             'Guest seconds from install worker start to readiness and registration.',
             'Cold open measures the launch worker to the tablet launch marker after',
             'reboot. Note visibility was checked separately. Guests ran concurrently.',
             'During cold reopens, two short host samples showed 0% idle CPU. The Mac',
             'reported 9224.81 MiB swap used. A separate process sample showed 14 rustc',
             'processes using about 761% CPU combined. This was an uncontrolled load.',
             'These times cannot establish a change in performance from 1.3.15.','']
    for arch in ('amd64','arm64'):
        lines.extend(review(arch, request))
    lines.extend(['Signed 1.3.14 rescue checked the proposed bundles in read-only guests.',
                  'The verity trees, embedded manifests and root payloads matched. All',
                  'five cold root readbacks match the proposed signing inputs.',
                  'The temporary construction envelopes do not authorize deployment.','',
                  'The offline packet contains two update manifests. The public certificate,',
                  'revocation list and kit checksum checks passed. The isolated signer',
                  'honored cancellation and refused a changed manifest. No production',
                  'private key was used. Signed installation and rollback remain pending.',
                  'Physical ARM64 testing remains pending.','',
                  'Request SHA-256  '+digest,'Kit checksum list SHA-256  '+sha(kit/'SHA256SUMS'),
                  'Installer SHA-256  '+candidate['helper_sha'],'Large files  '+str(bulk)])
    (out/'Verified-results.txt').write_text('\n'.join(lines)+'\n')
    sums = out/'Evidence-SHA256SUMS'
    paths = sorted(p for p in out.rglob('*') if not p.is_symlink() and p.is_file() and p!=sums
                   and p.name!='.DS_Store' and 'public-signatures' not in p.parts)
    sums.write_text(''.join(f'{sha(p)}  {p.relative_to(out)}\n' for p in paths))
    subprocess.run(['shasum','-a','256','--quiet','-c',sums.name],cwd=out,check=True)
    print(len(paths),'files verified',sha(sums))


if __name__=='__main__':
    main()
