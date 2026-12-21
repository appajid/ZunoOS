"""Exercise the saved Net board through ZunoOS's managed update and rollback."""
import argparse
import json
import runpy
from pathlib import Path

suite = runpy.run_path(str(Path(__file__).with_name('test-native-net.py')))
out = suite['build']/'net-ab-r1'
sha = suite['sha']
phases = ('baseline', 'stage-update', 'updated', 'rollback')


def run(arch, phase, attempt, app='net'):
    if app in ('drawing','geany','xarchiver'):
        app_suite=runpy.run_path(str(Path(__file__).with_name(f'test-native-{app}.py')))
        series=None
        version_a,version_b={'drawing':('1.3.6','1.3.7'),'geany':('1.3.7','1.3.8'),'xarchiver':('1.3.8','1.3.9')}[app]
    elif app in ('gnumeric','abiword'):
        app_suite=runpy.run_path(str(Path(__file__).with_name('test-native-gnumeric.py')))
        series='r1'
        version_a,version_b=('1.3.5','1.3.6') if app=='abiword' else ('1.3.4','1.3.5')
    else:
        app_suite=suite
        series='r2'
        version_a,version_b='1.3.3','1.3.4'
    work=app_suite['build']/f'{app}-ab-r1' 
    origin = app_suite['build']/f'native-{app}-r1'/arch
    if app=='drawing': origin=app_suite['out']/arch
    folder = work/arch
    folder.mkdir(exist_ok=True)
    accepted = folder/f'{phase}-accepted.json'
    if accepted.exists():
        raise FileExistsError(accepted)
    evidence = folder/f'{phase}-{attempt}'
    if phase=='baseline':
        if app in ('geany','drawing','xarchiver'): previous_dir=(origin/'install-accepted.json').resolve(strict=True).parent
        else: previous_dir=(origin/'r1-install.json').resolve(strict=True).parent if series=='r1' else origin/'r2-install'
    else:
        previous_dir=(folder/(phases[phases.index(phase)-1]+'-accepted.json')).resolve(strict=True).parent
    previous = json.loads((previous_dir/'receipt.json').read_bytes())
    updated = phase=='updated'
    root = (folder if updated else origin)/'root.squashfs'
    context = dict(evidence=evidence, slot='B' if updated else 'A', root=root,
                   version=version_b if updated else version_a, base=previous_dir.with_suffix('.qcow2'))
    if app in ('geany','xarchiver'):
        original_assets=origin.parent/'artifacts'/arch
        context['root']=root if updated else original_assets/'root.squashfs'
        base_assets=original_assets if phase=='baseline' else work/'artifacts'/arch
        context['base']=(base_assets/previous['disk']).resolve(strict=True)
    if phase=='stage-update':
        proof=json.loads((work/'signed-bundle-verification.json').read_bytes())['architectures'][arch]
        context['share']=folder/'media'
        assert sha(folder/'media/managed-alpha.raucb')==proof['bundle_sha256']
        assert sha(folder/'update-manifest.raucm')==proof['manifest_sha256']
        def stage(cmd, receipt):
            cmd('mount -t 9p -o ro,trans=virtio,version=9p2000.L rc2-qa /state/inbox')
            # A polling timeout after STAGE_BEGIN leaves the request in flight.
            # Query its status only. A fresh stage invocation would be a second request.
            status=cmd(
                'up=/usr/lib/zunoos/zuno-update; result=$("$up" stage managed-alpha.raucb 2>&1); '
                'rc=$?; echo "$result"; echo "$result" | grep -Fq "STAGE_BEGIN active=A" || exit 1; '
                'for poll in $(seq 1 120); do '
                'if [ "$rc" -ne 75 ] && ! echo "$result" | grep -Fxq "ZUNO_M9 ERROR worker query timed out"; then break; fi; '
                'sleep 3; result=$("$up" stage-status 2>&1); rc=$?; echo "$result"; done; exit "$rc"',
                timeout=1500)
            assert 'STAGE_COMPLETE inactive_ready=1 reboot_required=1' in status
            journal=cmd('journalctl -b --no-pager | grep -E "ZUNO_TRUST VERIFIED|INSTALL_WORKER_COMPLETE" | tail -6')
            (evidence/'update.log').write_text(status+'\n'+journal+'\n')
            assert 'ZUNO_TRUST VERIFIED manifest_sha256='+proof['manifest_sha256']+' payload_verity=1' in journal
            assert 'INSTALL_WORKER_COMPLETE verified_exit=0' in journal
            target=folder/'root.squashfs'
            actual=cmd(f'head -c {target.stat().st_size} /dev/vda5 | sha256sum',timeout=450).split()[0]
            assert actual==sha(target)
            receipt.update(proof,installed_root_sha256=actual)
        context['stage_update']=stage
    if updated:
        assert previous['installed_root_sha256']==sha(root)
    if phase=='rollback':
        assert previous['rollback_selected']=='A'
    if app in ('geany','drawing','xarchiver'):
        app_suite['run'](arch,phase,attempt,transition=context)
    elif app in ('gnumeric','abiword'):
        app_suite['run'](arch,series,phase,attempt,transition=context,app=app)
    else:
        app_suite['run'](arch,series,phase,transition=context)
    record=json.loads((evidence/'receipt.json').read_bytes())
    assert record['boot_id']!=previous['boot_id'] and record['state_uuid']==previous['state_uuid']
    accepted.symlink_to(evidence.name+'/receipt.json')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arch',choices=('amd64','arm64'))
    parser.add_argument('phase',choices=phases)
    parser.add_argument('--app',choices=('net','gnumeric','abiword','drawing','geany','xarchiver'),default='net')
    parser.add_argument('attempt',type=int)
    run(**vars(parser.parse_args()))
