"""Check Files across a desktop-installed signed 1.3.14 update and operator rollback."""
import argparse
import configparser
import json
import os
from pathlib import Path
import runpy
import subprocess

scripts = Path(__file__).resolve().parent
files = runpy.run_path(str(scripts/'check-1313-full-personal.py'))
previous = runpy.run_path(str(scripts/'check-signed-1313-backups.py'))
release, require, boots = (files[k] for k in ('release','require','boots'))
gate = files['gate']
bulk = files['bulk'].parent/'ZunoOS-full-personal-1314-r1'
evidence = files['reports'].parents[1]/'full-personal-1314-r1'
disks, logs = bulk/'signed-tests', evidence/'signed-tests'
pin = '66fcdc3f580fa2b4338081a6ee26601a4ea8ed1aa05a102a8beb8088579e0d94'
sha = release['sha']
read = previous['read']
hash_root = boots['prior']['retry']['rollback']['trial']['hash_root']


def run(arch, phase):
    directory = disks/arch
    out = logs/arch
    directory.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    ref, size = boots['verified_source'](arch)
    fixture = files['bulk']/arch/'fixture'
    require(sha(evidence/'Offline-Signing/signing-request.json') == pin, 'Reviewed packet')
    require(not fixture.with_suffix('.qcow2').stat().st_mode & 0o222, 'Read-only source')
    phases = {'baseline':(str(fixture),'1.3.13','B'), 'install':('baseline','1.3.13','B'),
              'updated':('install','1.3.14','A'), 'rollback':('updated','1.3.13','B'),
              'ordinary':('rollback','1.3.13','B')}
    parent, version, slot = phases[phase]
    if phase == 'baseline':
        require(hash_root(fixture.with_suffix('.qcow2'),directory,size,'B') == ref, 'Signed predecessor')
    else:
        record = read(evidence/'signed-bundle-verification.json')
        proof = record['architectures'][arch]
        require(record['request_sha256'] == pin and proof['manifest_sha256'] ==
                read(evidence/'Offline-Signing/signing-request.json')['inputs'][arch+'-update-manifest.raucm'] ==
                sha(evidence/arch/'update-manifest.raucm'), 'Assembled signed manifest')
        if phase == 'install':
            require(sha(evidence/arch/'media/managed-alpha.raucb') == proof['bundle_sha256'], 'Bundle readback')

    def workflow(ui):
        previous['identity'](ui,version,slot)
        if phase == 'install':
            previous['install_from_picker'](ui,proof)
            return
        ui.q.key('esc')
        if phase == 'baseline':
            files['verify_note'](ui.guest, files['old_name'])
            gate['check'](ui.guest, 'test ! -e /state/zuno-user/cedar.txt; test ! -e /state/.zuno-capacity-test')
            files['files']['native']['show_files'](ui)
            files['files']['preview'](ui, files['old_name'],files['old_body'])
            ui.q.key('esc')
        elif phase == 'updated':
            files['storage'](ui, True, sha(bulk/arch/'build-1/inputs/zuno-shell'))
            gate['check'](ui.guest,'rauc status mark-active other; systemctl stop rauc.service; sync; '
                          'grub-editenv /boot-state/grub/grubenv list | grep -Fx "ORDER=B A"')
        else:
            if phase == 'rollback':
                for name in files['notes']:
                    files['verify_note'](ui.guest,name)
            files['reopen'](ui)
    setup = gate['console']
    if phase == 'rollback':
        setup = gate['pressure']['restore_boot']
    if phase == 'ordinary':
        setup = None
    gate['session']['desktop']['exercise'](arch,'desktop',phase,parent,'reboot',location=(disks,logs),
        expected_version=version,expected_slot=slot,memory_mib=1024,qa_serial_setup=setup,workflow=workflow,
        update_folder=(evidence/arch/'media').resolve(strict=True) if phase == 'install' else None)
    trace = (out/phase/'boot.log').read_text()
    require(trace.count('GRUB_SELECT slot=')==1 and 'HEALTH_FAILED' not in trace and 'reboot: Power down' in trace,
            'Healthy boot and clean shutdown')
    if phase == 'baseline':
        release['write'](out/'baseline/result.json',dict(version=version,slot=slot,source_root=ref,
                         old_note_sha256=files['notes'][files['old_name']],new_note_absent=True))
    if phase == 'ordinary':
        require('systemd.debug_shell=' not in trace,'Ordinary boot')
        cfg = configparser.ConfigParser()
        cfg.read(evidence/arch/'update-manifest.raucm')
        image = directory/'ordinary.qcow2'
        a = hash_root(image,directory,cfg.getint('image.rootfs','size'),'A')
        b = hash_root(image,directory,size,'B')
        require(a['prefix_sha256']==cfg['image.rootfs']['sha256'] and b==ref,'Final signed slots')
        release['write'](out/'result.json',dict(architecture=arch,request_sha256=pin,signature=proof,
                                              updated_A=a,restored_B=b,notes=files['notes']))
    print(arch,phase,'passed',flush=True)


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arch',choices=('amd64','arm64'))
    parser.add_argument('phase',choices=('baseline','install','updated','rollback','ordinary','signed'))
    args=parser.parse_args()
    for phase in (('install','updated','rollback','ordinary') if args.phase=='signed' else (args.phase,)):
        run(args.arch,phase)
