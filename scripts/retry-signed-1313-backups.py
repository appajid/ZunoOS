"""Exercise the signed desktop picker from the actual recovered B disk."""
import argparse
import configparser
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import tempfile

scripts = Path(__file__).resolve().parent
rollback = runpy.run_path(str(scripts / 'check-1313-automatic-rollback.py'))
signed, require, sha, read = (rollback[k] for k in ('signed', 'require', 'sha', 'read'))
source = signed['evidence']
logs = source / 'recovered-picker-retry'
disks = signed['bulk'] / 'recovered-picker-retry'


def run(arch):
    parent = rollback['disks'] / arch / 'cold-boot.qcow2'
    recovered = read(rollback['logs'] / arch / 'result.json')
    baseline = read(signed['logs'] / arch / 'install/before.json')
    require(set(baseline) == set(signed['files']) and
            {k:v['sha256'] for k,v in baseline.items()} == recovered['matched_backups'], 'Recovery baseline')
    chain = json.loads(subprocess.check_output(['qemu-img','info','--backing-chain','--output=json',parent]))
    expected = [parent, parent.with_name('fallback.qcow2'), parent.with_name('trial.qcow2'),
                signed['disks'] / arch / 'install.qcow2']
    require([Path(item['filename']).resolve() for item in chain[:4]] == expected and
            all(not p.stat().st_mode & 0o222 for p in expected), 'Frozen recovery lineage')
    manifest = source / arch / 'update-manifest.raucm'
    request = source / 'Offline-Signing/signing-request.json'
    proof = read(source / 'signed-bundle-verification.json')['architectures'][arch]
    media = (source / arch / 'media').resolve()
    require(sha(request) == signed['pin'] and sha(manifest) == proof['manifest_sha256'] ==
            read(request)['inputs'][arch+'-update-manifest.raucm'] and
            sha(media/'managed-alpha.raucb') == proof['bundle_sha256'], 'Reviewed update')
    rescue = signed['release']['package'] / 'media' / arch / 'managed-alpha-rescue.img'
    require(sha(rescue) == read(source / arch / 'bundle-audit/verified.json')['rescue_sha256'], 'QA rescue identity')
    directory, out = disks / arch, logs / arch
    directory.mkdir(parents=True)
    out.mkdir(parents=True)
    fixture = directory/'recovered.qcow2'
    subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',parent,fixture],check=True)
    gate = signed['gate']
    with tempfile.TemporaryDirectory(dir=directory) as temp:
        gate['pressure']['control']['prepare_serial_fixture'](arch,fixture,out,rescue,arch,'raw',Path(temp))
    fixture.chmod(0o400)
    print(arch, 'recovered disk lineage and update verified', flush=True)

    def picker(ui):
        signed['install'](ui, arch, proof)
        require(read(ui.out/'before.json') == read(ui.out/'after-install.json') == baseline, 'Backups on B')

    def desktop(ui):
        signed['identity'](ui,'1.3.13','A')
        ui.q.key('esc')
        if ui.out.name == 'updated':
            require(signed['snapshot'](ui,'retained') == baseline, 'Retained backups on A')

    for label, ancestor, slot, version, setup, workflow in (
        ('picker','recovered','B','1.3.12',gate['console'],picker),
        ('updated','picker','A','1.3.13',gate['pressure']['restore_boot'],desktop),
        ('cold-boot','updated','A','1.3.13',None,desktop)):
        signed['session']['desktop']['exercise'](
            arch,'desktop',label,ancestor,'reboot',location=(disks,logs),expected_slot=slot,
            expected_version=version,qa_serial_setup=setup,workflow=workflow,
            update_folder=media if label=='picker' else None)
        trace = (out/label/'boot.log').read_text()
        require(re.findall(r'GRUB_SELECT slot=([AB])',trace) == [slot] and 'HEALTH_FAILED' not in trace,
                label+' boot sequence')
        markers = ['CONFIRM_MARKED slot='+slot, f'HEALTHY slot={slot} version={version}', 'LOGIN_ACTIVE']
        if label == 'picker':
            require(trace.count('INSTALL_WORKER_BEGIN') == 1, 'Expected a single picker installation')
            markers += ['ZUNO_UPDATE_UI FILES count=1','ZUNO_UPDATE_UI SUBMITTED',
                        'INSTALL_WORKER_BEGIN active=B bundle=managed-alpha.raucb',
                        'ZUNO_TRUST VERIFIED manifest_sha256='+proof['manifest_sha256']+' payload_verity=1',
                        'INSTALL_WORKER_COMPLETE verified_exit=0','ZUNO_UPDATE_UI READY']
        position = 0
        for marker in markers + ['reboot: Power down']:
            position = trace.index(marker,position) + len(marker)
        print(arch, label, 'passed', flush=True)
    cfg = configparser.ConfigParser()
    cfg.read(manifest)
    root = cfg['image.rootfs']
    final = rollback['trial']['hash_root'](directory/'cold-boot.qcow2',directory,int(root['size']),'A')
    require(final['prefix_sha256'] == root['sha256'], 'Installed slot A payload')
    (out/'result.json').write_text(json.dumps(dict(architecture=arch,recovered_disk=str(parent),
        recovered_version='1.3.12 B',version_after_retry='1.3.13 A', confirmed_cold_boot='1.3.13 A',
        bundle_sha256=proof['bundle_sha256'],manifest_sha256=proof['manifest_sha256'],
        payload_sha256=final['prefix_sha256'],baseline=str(signed['logs']/arch/'install/before.json'),
        retained_sha256=recovered['matched_backups']),indent=2)+'\n')


def report():
    lines = ['ZunoOS 1.3.13 | Desktop picker retry after automatic rollback', '9 December 2026', '']
    for arch in ('amd64','arm64'):
        result = read(logs/arch/'result.json')
        before = read(Path(result['baseline']))
        for rel in ('picker/before.json','picker/after-install.json','updated/retained.json'):
            require(read(logs/arch/rel) == before, arch+' '+rel)
        lines += [arch+' QEMU — PASS',
                  'Recovered 1.3.12 revision 2 B → desktop picker → signed 1.3.13 A.',
                  'A confirmed healthy, accepted graphical login, and booted directly again with ordinary boot configuration.',
                  'Signed bundle SHA-256: '+result['bundle_sha256'],
                  'Installed A payload SHA-256: '+result['payload_sha256'],
                  'Backup SHA-256 on B before and after the retry and on the first A boot:']
        lines += ['  '+before[k]['sha256']+'  '+k for k in signed['files']]
        lines.append('')
    lines += ['The desktop picker ran in a disposable child of the cold-boot disk saved by the automatic rollback test. Each guest authenticated the manifest and verity payload. The installer ran once. No manual slot selection was used.',
              'The hashes were read from the encrypted state volume and compared to each architecture’s original pre-update baseline. A temporary serial console enabled measurement and was removed for the final cold boot. QEMU overlays are on Seagate. Physical ARM64 testing remains pending.']
    (logs/'Verified-results.txt').write_text('\n'.join(lines)+'\n')
    sums = logs/'Evidence-SHA256SUMS'
    files = sorted(p for p in logs.rglob('*') if p.is_file() and p != sums)
    sums.write_text(''.join(f'{sha(p)}  {p.relative_to(logs)}\n' for p in files))
    subprocess.run(['shasum','-a','256','--quiet','-c',sums.name],cwd=logs,check=True)
    print(len(files),'evidence files verified')


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target',choices=('amd64','arm64','report'))
    target = parser.parse_args().target
    if target == 'report':
        report()
    else:
        run(target)
