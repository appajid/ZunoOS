"""Publish the A4 uninstall report only after all six guest receipts agree."""
import argparse
import hashlib
import json
from pathlib import Path

from PIL import Image


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def publish(build, attempt, signed=False, sevenzip_attempt=None):
    engineering = build / 'a4-guided-uninstall-r1'
    out = build / 'a4-uninstall-ab-r1' if signed else engineering
    slot = 'B' if signed else 'A'
    if signed:
        bundles = json.loads((out / 'signed-bundle-verification.json').read_text())
        preflight = json.loads((out / 'kit-preflight.json').read_text())
        assert bundles['request_sha256'] == preflight['signing_request_sha256'] == sha(out/'Offline-Signing/signing-request.json')
    build_log = (engineering / 'build-2.log').read_text()
    assert build_log.count('7 passed; 0 failed') == 2
    images = {}
    results = []
    for arch, apps in [('amd64', ['7zip', 'notepad']), ('arm64', ['notepad'])]:
        assert f'A4_UNINSTALL_ROOT_VERIFIED {arch}' in build_log
        assets = out / 'artifacts' / arch
        image = (assets if signed else assets / 'revision-2') / 'root.squashfs'
        root_hash = sha(image)
        if signed:
            proof = bundles['architectures'][arch]
            assert root_hash == preflight['architectures'][arch]['candidate_root_sha256']
            assert sha(out/'public-signatures'/f'{arch}-update.cms') == proof['cms_sha256']
            assert sha(assets/'media/managed-alpha.raucb') == proof['bundle_sha256']
            assert sha(assets/'update-manifest.raucm') == proof['manifest_sha256']
        else:
            assert root_hash == image.with_name('root.sha256').read_text().split()[0]
        parent = build / 'xarchiver-ab-r1' / 'artifacts' / arch / 'root.squashfs'
        images[arch] = dict(root_sha256=root_hash, compressed_bytes=image.stat().st_size,
                            change_from_1_3_9_bytes=image.stat().st_size - parent.stat().st_size)
        for app in apps:
            if signed:
                stage_path = (out/arch/f'stage-{app}-accepted.json').resolve(strict=True)
                stage = json.loads(stage_path.read_text())
                update = (stage_path.parent/'update.log').read_text()
                assert 'ZUNO_TRUST VERIFIED manifest_sha256='+proof['manifest_sha256']+' payload_verity=1' in update
                assert 'INSTALL_WORKER_COMPLETE verified_exit=0' in update and stage['installed_root_sha256']==root_hash
                assert sha(build/'xarchiver-ab-r1'/arch/'root.squashfs') == stage['previous_root_sha256']
                stage_runtime = json.loads((stage_path.parent/'runtime.json').read_text())
                assert stage_runtime['serial_sha256'] == sha(stage_path.parent/'desktop.serial.log')
                stages = images[arch].setdefault('update_installations', {})
                stages[app] = dict(receipt=str(stage_path.relative_to(out)), receipt_sha256=sha(stage_path),
                                   updater_log_sha256=sha(stage_path.parent/'update.log'))
            for choice in ('keep', 'delete'):
                trial = sevenzip_attempt if app == '7zip' and sevenzip_attempt is not None else attempt
                evidence = out / arch / f'{app}-{choice}-{trial}'
                receipt = json.loads((evidence / 'receipt.json').read_text())
                runtime = json.loads((evidence / 'runtime.json').read_text())
                log = evidence / 'desktop.serial.log'
                assert (receipt['architecture'], receipt['app'], receipt['choice']) == (arch, app, choice)
                assert receipt['root_sha256'] == root_hash and runtime['slot'] == slot
                if signed:
                    assert receipt['version'] == stage['version'] == '1.3.10'
                    assert receipt['slot'] == stage['installed_slot'] == slot
                    assert all(receipt[key] == stage[key] == value for key, value in proof.items())
                    assert Path(receipt['signed_parent']).name == stage['disk']
                assert runtime['architecture'] == arch and runtime['physical_ARM64'] == 'pending'
                assert runtime['serial_sha256'] == sha(log)
                assert all(receipt[k] for k in ('cancel_preserved', 'icon_absent_after_refresh', 'icon_restored_on_reinstall'))
                if choice == 'keep':
                    assert receipt['reinstalled_data_sha256'] == receipt['original_sha256']
                else:
                    assert receipt['original_data_absent_after_reinstall']
                serial = log.read_bytes()
                offset = 0
                for marker in (f'ZUNO_M9 HEALTHY slot={slot}'.encode(), b'ZUNO_GUIDED REMOVE_REVIEW', b'ZUNO_GUIDED REMOVE_REVIEW',
                               b'ZUNO_GUIDED REMOVED', b'ZUNO_GUIDED CONFIRMED', b'ZUNO_GUIDED INSTALLED', b'reboot: Power down'):
                    offset = serial.index(marker, offset) + len(marker)
                screens = runtime['screenshots']
                assert {'launcher-before', 'after-cancel', 'launcher-after', 'launcher-refreshed',
                        'launcher-reinstalled', 'review-default', 'review-confirm'} <= screens.keys()
                for label, frame in screens.items():
                    path = evidence / (label + '.png')
                    assert frame['png_sha256'] == sha(path)
                    with Image.open(path) as im:
                        assert frame['rgb_sha256'] == hashlib.sha256(im.convert('RGB').tobytes()).hexdigest()
                if app == 'notepad':
                    baseline = json.loads((Path(receipt['parent']).with_suffix('') / 'pass.json').read_text())
                    assert receipt['note'] == baseline['notepad']['note']
                results.append(dict(**receipt, evidence=str(evidence.relative_to(out)), serial_sha256=sha(log),
                                    qemu_version=runtime['qemu_version']))
    assert len({r['boot_id'] for r in results}) == 6
    assert len({r['personal_sha256'] for r in results}) == 1
    report = dict(gate='A4 guided uninstall', status='verified in QEMU', production_signed=signed,
                  physical_ARM64='pending', images=images, tests=results)
    if signed and sevenzip_attempt == 2:
        archive = build/'dual-note-auto-rollback-r1/amd64/install-2'
        stage = (out/'amd64/stage-7zip-accepted.json').resolve().parent
        assert (stage/'inherited-grub.cfg').read_bytes() == (archive/'boot-fault.cfg').read_bytes()
        assert (stage/'clean-grub.cfg').read_bytes() == (archive/'boot-original.cfg').read_bytes()
        for choice in ('keep','delete'):
            failed_boot=(out/'amd64'/f'7zip-{choice}-1'/'desktop.serial.log').read_bytes()
            assert b'HEALTH_FAILED slot=B version=1.3.10' in failed_boot and b'ZUNO_GUIDED REMOVE_REVIEW' not in failed_boot
        report['fixture_repair'] = dict(app='7zip', before_sha256=sha(stage/'inherited-grub.cfg'),
                                        after_sha256=sha(stage/'clean-grub.cfg'), signed_root_changed=False)
    if signed:
        report.update(version='1.3.10', boot_slot=slot, request_sha256=bundles['request_sha256'])
    (out / 'verified-results.json').write_text(json.dumps(report, indent=2) + '\n')
    lines = [
        'ZunoOS A4 guided uninstall qualification', '',
        ('All six cases passed after installing the signed 1.3.10 update and booting slot B.'
         if signed else 'All six cases passed on engineering images derived from the signed 1.3.9 roots.'),
        'Each case used an independent disposable overlay and a fresh guest boot.', '',
        'Application                            Keep and reinstall      Delete and reinstall',
        '7-Zip 26.06 x64 / x86-64               PASS                    PASS',
        'Android Notepad 3.0.6 / x86-64         PASS                    PASS',
        'Android Notepad 3.0.6 / ARM64          PASS                    PASS', '',
        'In every case Cancel preserved the launcher entry and original data. After confirmed',
        'removal the registered entry and rendered icon disappeared, including after leaving',
        'and reopening Applications. Reinstall through Files restored the launcher entry.',
        'A separate file in Personal retained its original SHA-256 throughout.', '',
        'Keep saved data was selected by default. For 7-Zip, Keep preserved the original ZIP',
        'in its private workspace byte for byte. Delete removed it and reinstall did not',
        'restore it. For Notepad, Keep preserved the original note and database SHA-256.',
        'Delete removed the old database. A query after reinstall confirmed the old note',
        'was absent. The APK and package identity were checked by the guided installer.', '',
        'Implementation reuses the existing shell, control service, Wine and Android package',
        'manager. An idle desktop now polls pending removal until it can refresh the launcher.',
        'Seven Rust control-service tests passed for each architecture in the engineering build.', '',
    ]
    lines += [f"{arch} compressed root: {i['compressed_bytes']:,} bytes ({i['change_from_1_3_9_bytes']:+,} bytes vs. 1.3.9)"
              for arch, i in images.items()]
    if signed:
        lines += ['', 'Both CMS signatures verified against the enrolled update leaf and the original request.',
                  'The guest updater verified manifest and payload integrity before staging slot B.',
                  'Each test checked the running version and slot B root hash against the signed manifest.']
    if report.get('fixture_repair'):
        lines += ['', 'Both initial 7-Zip boots hit the deliberately masked desktop from an earlier',
                  'rollback drill. Its GRUB config matched the archived fault fixture. The repeat',
                  'runs used the archived pre-drill config on a disposable disk and the same signed',
                  'bundle. Only the repeat runs reached the uninstall screen and counted as passes.']
    lines += ['', ('Physical ARM64 qualification is pending.' if signed else 'The candidate changes are unsigned. Physical ARM64 qualification is pending.'),
              'Small evidence files are on Macintosh HD2. The large candidate roots and scratch',
              'overlays are on Seagate. verified-results.json points to each guest receipt,',
              'serial log and screenshot directory.']
    (out / 'Verification.txt').write_text('\n'.join(lines) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('attempt', type=int)
    parser.add_argument('--signed', action='store_true')
    parser.add_argument('--sevenzip-attempt', type=int)
    args = parser.parse_args()
    publish((Path(__file__).resolve().parents[1] / 'build').resolve(strict=True), args.attempt, args.signed, args.sevenzip_attempt)
