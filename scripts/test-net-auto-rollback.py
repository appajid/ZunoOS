"""Boot the signed Net trial from a disposable fault overlay and reopen its saved game."""
import argparse
import json
import runpy
from pathlib import Path

suite=runpy.run_path(str(Path(__file__).with_name('test-native-net.py')))
build=suite['build']
signed=build/'net-ab-r1'
out=build/'net-auto-rollback-r1'
sha=suite['sha']


def read(path):
    return json.loads(path.read_bytes())


def run(arch,attempt,app='net'):
    sheet=app=='gnumeric'
    app_suite=runpy.run_path(str(Path(__file__).with_name(f'test-native-{app}.py'))) if app!='net' else suite
    signed=build/f'{app}-ab-r1'
    out=build/f'{app}-auto-rollback-r1'
    source=signed/arch
    work=out/arch
    accepted=work/'automatic-accepted.json'
    if accepted.exists():raise FileExistsError(accepted)
    install=read(source/'stage-update-accepted.json')
    fixture=read(work/'prepared.json')
    proof=read(signed/'signed-bundle-verification.json')['architectures'][arch]
    assert all(install[k]==v for k,v in proof.items())
    assert sha(source/'media/managed-alpha.raucb')==proof['bundle_sha256']
    assert sha(source/'root.squashfs')==fixture['signed_b_sha256']==install['installed_root_sha256']
    disks=signed/'artifacts'/arch if app in ('geany','xarchiver') else source
    assert (disks/install['disk']).resolve(strict=True)==Path(fixture['parent'])
    evidence=work/f'automatic-{attempt}'
    versions={'net':('1.3.3','1.3.4'),'gnumeric':('1.3.4','1.3.5'),'drawing':('1.3.6','1.3.7'),'geany':('1.3.7','1.3.8'),'xarchiver':('1.3.8','1.3.9')}
    version_a,version_b=versions[app]
    context=dict(evidence=evidence,base=work/'prepared.qcow2',slot='A',version=version_a,
                 root=app_suite['out']/arch/'root.squashfs',trial_root=source/'root.squashfs',
                 trial_root_sha256=install['installed_root_sha256'],failed_trial_version=version_b)
    if app in ('geany','xarchiver'):
        context['root']=app_suite['out']/'artifacts'/arch/'root.squashfs'
        context['disk']=evidence.with_suffix('.qcow2')
    if app in ('drawing','geany','xarchiver'):
        app_suite['run'](arch,'automatic',attempt,transition=context)
    elif sheet:
        app_suite['run'](arch,'r1','automatic',attempt,transition=context)
    else:
        suite['run'](arch,'r2','automatic',transition=context)
    result=read(evidence/'receipt.json')
    assert result['state_uuid']==install['state_uuid'] and result['boot_id']!=install['boot_id']
    digests={'gnumeric':['workbook_sha256'],'net':['reopened_sha256'],'drawing':['file_sha256','pixel_sha256'],'geany':['saved_sha256','answer'],'xarchiver':['saved_sha256','member_sha256','member']}
    assert all(result[key]==install[key] for key in digests[app])
    accepted.symlink_to(evidence.name+'/receipt.json')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arch',choices=('amd64','arm64'))
    parser.add_argument('attempt',type=int)
    parser.add_argument('--app',choices=('net','gnumeric','drawing','geany','xarchiver'),default='net')
    run(**vars(parser.parse_args()))
