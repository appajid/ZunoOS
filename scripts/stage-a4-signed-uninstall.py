"""Install the signed 1.3.10 update from the 1.3.9 slot A with existing app data."""
import argparse
import base64
import configparser
import json
from pathlib import Path
import runpy
import subprocess
import tempfile

scripts = Path(__file__).resolve().parent
qa = runpy.run_path(str(scripts / 'test-third-party-apk.py'))
desktop = qa['DESKTOP']
build = (scripts.parent / 'build').resolve()
work = build / 'a4-uninstall-ab-r1'


def manifest_root(folder):
    config = configparser.ConfigParser()
    config.read(folder / 'update-manifest.raucm')
    digest = config['image.rootfs']['sha256']
    assert desktop['sha'](folder / 'root.squashfs') == digest
    return digest


def run(arch, app, attempt):
    if app == '7zip' and arch != 'amd64':
        raise ValueError('7-Zip requires amd64')
    folder = work / arch
    assets = (work / 'artifacts' / arch).resolve(strict=True)
    evidence = folder / f'stage-{app}-{attempt}'
    baseline = assets / (evidence.name + '-baseline.qcow2')
    staged = assets / (evidence.name + '.qcow2')
    accepted = folder / f'stage-{app}-accepted.json'
    if any(path.exists() for path in (baseline, staged, evidence, accepted)):
        raise FileExistsError(evidence)
    source = (build / 'guided-apk-r1' / arch / 'pad-boot-4.qcow2' if app == 'notepad'
              else build / 'guided-7zip-r1/reboot-2.qcow2')
    prior = build / 'xarchiver-ab-r1' / arch
    original_sha = manifest_root(prior)
    target_sha = manifest_root(folder)
    proof = json.loads((work / 'signed-bundle-verification.json').read_bytes())['architectures'][arch]
    assert desktop['sha'](folder/'media/managed-alpha.raucb') == proof['bundle_sha256']
    assert desktop['sha'](folder/'update-manifest.raucm') == proof['manifest_sha256']
    subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',source.resolve(strict=True),baseline],check=True)
    baseline.chmod(0o600)
    with tempfile.TemporaryDirectory() as scratch:
        runpy.run_path(str(scripts/'run-rc2-version.py'))['write_root_slot'](
            build/'notepad-ab-persistence-r1'/arch/'baseline.raw',prior/'root.squashfs',baseline,Path(scratch),'A')

    def stage(when, q, log, action, wait, login, capture, send, type_text):
        if when == 'greeter':
            wait('root@zunoos:/#')
            action('A4_STAGE_READY',lambda:send("stty -echo; echo A4_STAGE_''READY"))
            return
        cmd = qa['serial_command'](log,send,q.process)
        if app == '7zip':
            # The installed 7-Zip fixture descends from a deliberate slot-B failure drill.
            # Restore its recorded pre-drill boot entry only on this disposable overlay.
            cfg='/boot-state/grub/grub.cfg'
            previous_test=build/'dual-note-auto-rollback-r1'/arch/'install-2'
            clean=(previous_test/'boot-original.cfg').read_bytes()
            fault=(previous_test/'boot-fault.cfg').read_bytes()
            current=cmd('cat '+cfg)
            if current != clean.decode().strip():
                (evidence/'inherited-grub.cfg').write_text(current+'\n')
                assert current == fault.decode().strip(), 'Unexpected inherited boot configuration'
                encoded=base64.b64encode(clean).decode()
                # Keep serial lines short enough for the emulated console.
                cmd('umask 077; : >/run/a4-grub.b64')
                for start in range(0,len(encoded),160):
                    cmd('echo '+encoded[start:start+160]+' >>/run/a4-grub.b64')
                cmd('base64 -d /run/a4-grub.b64 >'+cfg+' && sync')
            assert cmd('cat '+cfg)==clean.decode().strip()
            assert 'systemd.mask=zuno-session.service' not in clean.decode()
            (evidence/'clean-grub.cfg').write_bytes(clean)
        assert cmd('cat /usr/lib/zunoos/system-version') == '1.3.9'
        assert cmd(f'head -c {(prior/"root.squashfs").stat().st_size} /dev/vda4 | sha256sum',timeout=450).split()[0] == original_sha
        cmd('mount -t 9p -o ro,trans=virtio,version=9p2000.L rc2-qa /state/inbox')
        status=cmd('up=/usr/lib/zunoos/zuno-update; result=$("$up" stage managed-alpha.raucb 2>&1); '
                   'rc=$?; echo "$result"; echo "$result" | grep -Fq "STAGE_BEGIN active=A" || exit 1; '
                   'for poll in $(seq 1 120); do if [ "$rc" -ne 75 ] && ! echo "$result" | grep -Fxq "ZUNO_M9 ERROR worker query timed out"; then break; fi; '
                   'sleep 3; result=$("$up" stage-status 2>&1); rc=$?; echo "$result"; done; exit "$rc"',timeout=1500)
        journal=cmd('journalctl -b --no-pager | grep -E "ZUNO_TRUST VERIFIED|INSTALL_WORKER_COMPLETE" | tail -6')
        (evidence/'update.log').write_text(status+'\n'+journal+'\n')
        assert 'STAGE_COMPLETE inactive_ready=1 reboot_required=1' in status
        assert 'ZUNO_TRUST VERIFIED manifest_sha256='+proof['manifest_sha256']+' payload_verity=1' in journal
        assert 'INSTALL_WORKER_COMPLETE verified_exit=0' in journal
        assert cmd(f'head -c {(folder/"root.squashfs").stat().st_size} /dev/vda5 | sha256sum',timeout=450).split()[0] == target_sha

    desktop['run'](arch,baseline,staged,evidence,image_format='qcow2',authorization=stage,
                   qa_share=folder/'media',memory_mib=2048,shutdown_via_console=True)
    record=dict(architecture=arch,app=app,version='1.3.10',previous_root_sha256=original_sha,
                installed_slot='B',installed_root_sha256=target_sha,disk=staged.name,**proof)
    (evidence/'receipt.json').write_text(json.dumps(record,indent=2)+'\n')
    accepted.symlink_to(evidence.name+'/receipt.json')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('arch',choices=('amd64','arm64'))
    p.add_argument('app',choices=('7zip','notepad'))
    p.add_argument('attempt',type=int)
    run(**vars(p.parse_args()))
