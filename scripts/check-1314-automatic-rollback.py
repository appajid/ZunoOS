"""Re-stage signed A with both existing notes, fail its first boot and inspect B."""
import argparse
import configparser
import os
from pathlib import Path
import re
import runpy
import subprocess

scripts = Path(__file__).resolve().parent
signed = runpy.run_path(str(scripts/'check-signed-1314-files.py'))
trial = runpy.run_path(str(scripts/'test-picker-1312-auto-rollback.py'))
gate, desktop, files = signed['gate'], signed['previous'], signed['files']
read, require, sha = (signed[k] for k in ('read','require','sha'))
disks, evidence = signed['bulk']/'automatic-rollback', signed['evidence']/'automatic-rollback'


def check_notes(ui):
    command = 'cd /state/zuno-user; sha256sum copper.txt cedar.txt'
    for name, digest in files['notes'].items():
        command += f'; echo "{digest}  {name}" | sha256sum -c -'
    gate['check'](ui.guest, command)
    files['reopen'](ui)


def test(arch):
    folder, out = disks/arch, evidence/arch
    folder.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    parent = signed['disks']/arch/'updated'
    old = read(signed['logs']/arch/'result.json')
    source = signed['evidence']
    proof = read(source/'signed-bundle-verification.json')
    request = source/'Offline-Signing/signing-request.json'
    manifest = source/arch/'update-manifest.raucm'
    bundle = source/arch/'media/managed-alpha.raucb'
    cms = source/'public-signatures'/(arch+'-update.cms')
    require(proof['request_sha256']==sha(request)==signed['pin'], 'Reviewed request')
    sig = proof['architectures'][arch]
    require(sha(cms)==sig['cms_sha256'] and sha(bundle)==sig['bundle_sha256'] and
            sha(manifest)==sig['manifest_sha256']==read(request)['inputs'][arch+'-update-manifest.raucm'],
            'Retained production signatures and corresponding bundle')
    cfg = configparser.ConfigParser()
    cfg.read(manifest)
    reference, size = signed['boots']['verified_source'](arch)
    require(cfg['update']['version']=='1.3.14' and cfg['update']['compatible']==f'zunoos-managed-alpha-{arch}-update'
            and old['updated_A']['prefix_sha256']==cfg['image.rootfs']['sha256'] and old['restored_B']==reference
            and old['notes']==files['notes'], 'Prior lineage')
    rescue = signed['boots']['package']/'media'/arch/'managed-alpha-rescue.img'
    require(sha(rescue)==read(source/arch/'bundle-audit/verified.json')['rescue_sha256'], 'Rescue identity')
    def slots(path):
        a = signed['hash_root'](path,folder,cfg.getint('image.rootfs','size'),'A')
        b = signed['hash_root'](path,folder,size,'B')
        require(a==old['updated_A'] and b==reference,'Installed A and B identity')
        return {'A':a,'B':b}
    def stage(ui):
        check_notes(ui)
        desktop['identity'](ui,'1.3.13','B')
        desktop['install_from_picker'](ui,sig)
    def recovered(ui):
        desktop['identity'](ui,'1.3.13','B')
        ui.q.key('esc')
        if ui.out.name=='fallback':
            check_notes(ui)
        else:
            files['reopen'](ui)
    exercise = gate['session']['desktop']['exercise']
    opts = dict(location=(disks,evidence),expected_slot='B',expected_version='1.3.13',memory_mib=1024)
    exercise(arch,'desktop','stage',str(parent),'reboot',workflow=stage,
             update_folder=bundle.parent.resolve(strict=True),qa_serial_setup=gate['console'],**opts)
    staged = folder/'stage.qcow2'
    print(arch,'signed update re-staged with existing notes',flush=True)
    trial['arm_trial'](arch,staged,folder/'trial.qcow2',out,rescue,slot='A')
    print(arch,'armed desktop health failure on trial A',flush=True)
    exercise(arch,'desktop','fallback','trial','reboot',failed_trial='1.3.14',
             qa_serial_setup=gate['pressure']['restore_boot'],workflow=recovered,**opts)
    print(arch,'automatic fallback and note checks passed',flush=True)
    exercise(arch,'desktop','ordinary','fallback','reboot',workflow=recovered,**opts)
    for phase, order in [('stage',['B']),('fallback',['A','B']),('ordinary',['B'])]:
        trace = (out/phase/'boot.log').read_text()
        require(re.findall(r'GRUB_SELECT slot=([AB])',trace)==order, 'Selection order')
        fault = int(phase=='fallback')
        require(trace.count('HEALTH_FAILED slot=A version=1.3.14 reboot_for_bootloader_fallback=1')==fault
                and trace.count('reboot: Restarting system')==fault and 'CONFIRM_MARKED slot=A' not in trace
                and 'HEALTHY slot=A' not in trace, 'Automatic restart from unconfirmed A')
        require(all(t in trace for t in ('CONFIRM_MARKED slot=B','HEALTHY slot=B version=1.3.13',
                'LOGIN_ACTIVE','reboot: Power down')), 'Healthy recovered session')
        if phase!='ordinary':
            for name,digest in files['notes'].items():
                require(f'{digest}  {name}' in trace,'Measured note checksum')
        else:
            require('systemd.debug_shell=' not in trace and 'systemd.mask=zuno-session.service' not in trace,
                    'Ordinary boot configuration')
    before = slots(staged)
    require(slots(folder/'ordinary.qcow2')==before,'Full root partitions before and after failure')
    signed['release']['write'](out/'result.json',dict(architecture=arch,failed='1.3.14 A',
        recovered='1.3.13 B',selection=['A','B'],next_cold_boot='B',notes=files['notes'],slots=before,
        manifest_sha256=sha(manifest),cms_sha256=sha(cms),parent=str(parent)+'.qcow2'))
    print(arch,'ordinary boot and signed root readbacks passed',flush=True)


def summarize():
    lines = ['ZunoOS 1.3.14 | Automatic rollback after a failed slot A trial', '10 December 2026', '',
             'PASS on x86-64 and ARM64 QEMU. Each guest used two vCPUs and 1 GiB RAM.',
             'Using disposable descendants of the signed Files test, the desktop picker on 1.3.13 B',
             're-staged the signed 1.3.14 update to A with the original copper.txt and cedar.txt present.',
             'Signed rescue masked the graphical session on A only and verified that GRUB order and',
             'trial counters were unchanged by the fault. The normal encrypted-state unlocks were supplied.', '']
    for arch in ('amd64','arm64'):
        r=read(evidence/arch/'result.json')
        require(r['architecture']==arch and r['selection']==['A','B'] and r['notes']==files['notes'],'Gate result')
        fallback = (evidence/arch/'fallback/boot.log').read_text().split('GRUB_SELECT slot=B')[-1]
        retries = fallback.count('ZUNO_M9 CONFIRM_RETRY')
        lines += [arch+' | PASS', '  Failed A health check, one guest-initiated reboot, B confirmed healthy on 1.3.13.',
                  f'  Recovered B confirmation retries before success: {retries}.',
                  '  Files opened both notes on recovered B and on a further ordinary cold boot.',
                  '  Signed A payload SHA-256  '+r['slots']['A']['prefix_sha256'],
                  '  Original and recovered B partition SHA-256  '+r['slots']['B']['partition_sha256'], '']
    lines += ['Measured note SHA-256 before staging and after automatic rollback']
    lines += [name+'  '+digest for name,digest in files['notes'].items()]
    lines += ['', 'Both root partitions matched their pre-failure readbacks. During fallback the guest',
              'selected B without an operator slot-selection or reboot command. This rehearsed failure',
              'of the graphical session during a trial boot. Physical ARM64 testing remains pending.']
    (evidence/'Verified-results.txt').write_text('\n'.join(lines)+'\n')
    manifest = evidence/'Evidence-SHA256SUMS'
    paths=sorted(p for p in evidence.rglob('*') if p.is_file() and p!=manifest)
    manifest.write_text(''.join(f'{sha(p)}  {p.relative_to(evidence)}\n' for p in paths))
    subprocess.run(['shasum','-a','256','--quiet','-c',manifest.name],cwd=evidence,check=True)
    print(len(paths),'evidence files verified')


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase',choices=('amd64','arm64','report'))
    phase=parser.parse_args().phase
    if phase=='report':
        summarize()
    else:
        test(phase)
