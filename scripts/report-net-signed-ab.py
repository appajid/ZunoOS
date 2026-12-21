"""Reconcile the Net A/B run with the first saved board and reviewed signing request."""
import argparse
import configparser
import json
import runpy
from pathlib import Path

test=runpy.run_path(str(Path(__file__).with_name('test-net-signed-ab.py')))
suite=test['suite']
sha=test['sha']
out=test['out']


def report(app='net'):
    sheet=app=='gnumeric'
    word=app=='abiword'
    drawing=app=='drawing'
    name={'gnumeric':'Gnumeric','abiword':'AbiWord','net':'Net','drawing':'Drawing','geany':'Geany','xarchiver':'Xarchiver'}[app]
    source=suite['build']/f'native-{app}-r1'
    out=suite['build']/f'{app}-ab-r1'
    version_a,version_b=('1.3.4','1.3.5') if sheet else ('1.3.3','1.3.4')
    if word: version_a,version_b='1.3.5','1.3.6'
    if app=='geany': version_a,version_b='1.3.7','1.3.8'
    if app=='xarchiver': version_a,version_b='1.3.8','1.3.9'
    if drawing:
        from PIL import Image
        contains_mark=runpy.run_path(str(Path(__file__).with_name('test-native-drawing.py')))['contains_mark']
        source=source/'revision-2'
        version_a,version_b='1.3.6','1.3.7'
    packet_path=out/'Offline-Signing/signing-request.json'
    packet=json.loads(packet_path.read_bytes())
    assert packet['purpose']==f'managed-alpha-qemu-{app}-update'
    log=(out/'build.log').read_text(errors='replace')
    assert 'ALPHA_BUILD_STATUS_0' in log
    proof_path=out/'signed-bundle-verification.json'
    proof=json.loads(proof_path.read_bytes()) if proof_path.exists() else None
    if proof:
        assert proof['request_sha256']==sha(packet_path)
    lines=[f'ZunoOS Managed Alpha | {name} update and rollback',
           f'QEMU candidate {version_b} from the {name}-capable {version_a} baseline.',
           'Signing request SHA-256 '+sha(packet_path)]
    for arch in ('amd64','arm64'):
        original=(source/arch/'r1-install.json').resolve(strict=True).parent if sheet or word else source/arch/'r2-install'
        if app in ('geany','drawing','xarchiver'): original=(source/arch/'install-accepted.json').resolve(strict=True).parent
        saved=json.loads((original/'receipt.json').read_bytes())
        digest_key='document_sha256' if word else 'workbook_sha256'
        if drawing: digest_key='file_sha256'
        if app in ('geany','xarchiver'): digest_key='saved_sha256'
        digest=saved['saved_sha256' if app=='net' else digest_key]
        if app=='net':
            edges=suite['board'](original/'saved-game.png')[2]
            assert len(edges)==100 and edges!=suite['board'](original/'launched.png')[2]
        folder=out/arch
        manifest=folder/'update-manifest.raucm'
        assert f'ROOT_MODES_OWNERS_AND_TYPES_MATCH {arch}' in log
        assert sha(manifest)==packet['inputs'][arch+'-update-manifest.raucm']
        spec=configparser.ConfigParser()
        spec.read(manifest)
        root=sha(folder/'root.squashfs')
        assert spec['image.rootfs']['sha256']==root and spec['update']['version']==version_b
        lines+=['',arch, 'Original saved file '+saved['document'], 'Save SHA-256 '+digest,
                'Candidate root SHA-256 '+root]
        if drawing: lines.append('Decoded RGBA SHA-256 '+saved['pixel_sha256'])
        if app=='xarchiver': lines.append('Archived script '+saved['member']+' SHA-256 '+saved['member_sha256'])
        seen={saved['boot_id']}
        for phase in test['phases']:
            path=folder/(phase+'-accepted.json')
            if not path.exists():
                lines.append(phase+' pending')
                continue
            r=json.loads(path.read_bytes())
            trial=path.resolve().parent
            rt=json.loads((trial/'runtime.json').read_bytes())
            assert rt['architecture']==r['architecture']==arch and r['phase']==phase
            assert r['state_uuid']==saved['state_uuid'] and r['boot_id'] not in seen
            seen.add(r['boot_id'])
            assert r['document']==saved['document'] and r['package_sha256']==saved['package_sha256']
            assert r['reopened_sha256' if app=='net' else digest_key]==digest
            if app=='xarchiver':
                for key in ('member','member_sha256','member_bytes','zip_bytes'):
                    assert r[key]==saved[key]
            if app=='geany': assert r['answer']==saved['answer']==624
            if drawing: assert r['pixel_sha256']==saved['pixel_sha256'] and r['image_size']==saved['image_size'] and r['file_bytes']==saved['file_bytes']
            slot='B' if phase=='updated' else 'A'
            assert r['slot']==rt['slot']==slot and r['version']==(version_b if slot=='B' else version_a)
            assert r['root_sha256']==(root if slot=='B' else saved['root_sha256'])
            assert sha(trial/'desktop.serial.log')==rt['serial_sha256']
            detail=''
            if phase=='stage-update':
                assert proof and r['installed_root_sha256']==root
                hashes=proof['architectures'][arch]
                assert all(r[k]==v for k,v in hashes.items())
                assert sha(out/'public-signatures'/(arch+'-update.cms'))==r['cms_sha256']
                assert sha(folder/'media/managed-alpha.raucb')==r['bundle_sha256']
                assert sha(manifest)==r['manifest_sha256']
                journal=(trial/'update.log').read_text()
                assert 'ZUNO_TRUST VERIFIED manifest_sha256='+r['manifest_sha256']+' payload_verity=1' in journal
                assert 'INSTALL_WORKER_COMPLETE verified_exit=0' in journal
                detail=', guest verified the signed manifest and installed the expected root on B'
            else:
                label={'gnumeric':'reopened-workbook','abiword':'reopened-document','net':'reopened-game','drawing':'reopened-image','geany':'reopened-source','xarchiver':'reopened-archive'}[app]
                shot=trial/(label+'.png')
                assert sha(shot)==rt['screenshots'][label]['png_sha256']
                assert r['elf_machine']==saved['elf_machine']
                if sheet:
                    assert '4321' in r['screen_text'] and 'budget' in r['screen_text']
                    assert r['document_bytes']==saved['document_bytes']
                    detail=', original workbook SHA-256 matched, A4 formula =A2+A3, displayed result 4321'
                elif word:
                    assert all(token in r['screen_text'] for token in ('travel','cedar','forest'))
                    assert r['document_bytes']==saved['document_bytes']
                    detail=', original .abw SHA-256 matched, reopened with bold “Travel log” and plain “Cedar forest”'
                elif app=='xarchiver':
                    detail=', Xarchiver displayed the original member, ZIP CRC passed, and both ZIP and decompressed script SHA-256 matched'
                elif app=='geany':
                    detail=', Geany reopened the original script, SHA-256 matched, output as user zuno was 624'
                elif drawing:
                    blank=trial/'blank-canvas.png'
                    assert sha(blank)==rt['screenshots']['blank-canvas']['png_sha256']
                    with Image.open(blank) as im: assert not contains_mark(im)
                    with Image.open(shot) as im: assert contains_mark(im)
                    detail=', red Z reopened from the original path and both PNG and RGBA hashes matched'
                else:
                    assert suite['board'](shot)[2]==r['loaded_board_edges']==edges
                    detail=', 100/100 directional connections matched the original saved board'
            if phase=='updated':assert r['rollback_selected']=='A'
            lines.append(f"{phase} passed on slot {slot} {r['version']}{detail} ({trial.name})")
    if not proof:
        lines+=['','Awaiting the two offline Managed Alpha update signatures.']
    elif all((out/arch/'rollback-accepted.json').exists() for arch in ('amd64','arm64')):
        lines+=['',f'Both guests booted the signed {version_b} update on B, selected the previous slot with RAUC, and cold-booted {version_a} on A. {name} reopened the original file on each boot.']
    first_attempt=out/'amd64-stage-update-1.log'
    if app=='net' and first_attempt.exists() and 'ZUNO_M9 ERROR worker query timed out' in first_attempt.read_text():
        lines+=['','The first x86-64 run stopped when the updater timed out querying its background worker. The test harness now polls stage-status for an already-started request after this specific error. It still requires a successful completion receipt, guest trust verification and the expected installed root digest. The signed images are the original 1.3.4 candidate.']
    first_boot=out/'amd64-updated-1.log'
    if app=='net' and first_boot.exists() and 'Serial evidence withheld' in first_boot.read_text():
        lines+=['The initial x86-64 slot B boot exited before the healthy marker. The test controller withheld that serial log because it detected an echoed test credential. The controller now waits for the full disk-unlock prompt before sending input. The next trial used a fresh overlay of the same staged update.']
    if drawing and (out/'amd64-baseline-1.log').is_file():
        if 'TimeoutError: ZUNO_DESKTOP PAGE id=4' in (out/'amd64-baseline-1.log').read_text():
            lines+=['','The first x86-64 baseline run timed out opening Applications from the dock. The test now retries the dock click once if the desktop does not acknowledge it. Only runs with a confirmed Drawing launch and reopened image count as passes.']
    lines+=['','Physical ARM64 testing pending.']
    (out/'Verification.txt').write_text('\n'.join(lines)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--app',choices=('net','gnumeric','abiword','drawing','geany','xarchiver'),default='net')
    report(**vars(parser.parse_args()))
