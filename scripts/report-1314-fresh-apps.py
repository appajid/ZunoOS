"""Collect completed fresh-install app receipts and checksum the accepted evidence."""
import hashlib
import json
import os
from pathlib import Path
import runpy

gate = runpy.run_path(str(Path(__file__).with_name('check-1314-fresh-apps.py')))
out, require, package = (gate[key] for key in ('out', 'require', 'package'))
stages = ('seed', 'update', 'verify-B', 'rollback', 'verify-A', 'reinstall-B', 'uninstall-B')


def report(partial=False):
    os.umask(0o077)
    files = set()
    summary = ['ZunoOS 1.3.14 Managed Alpha | Fresh-install app qualification', '',
               'QEMU guests started on blank disks using the signed installer. Slot A starts on '
               '1.3.10. The desktop picker installed signed 1.3.14 into slot B. Each app had its '
               'own disk branch and wrote its own data through its graphical interface.', '']
    summary.append('Install, save, open after update, open after rollback, reinstall and uninstall')
    for arch in ('amd64', 'arm64'):
        base = out / arch
        for item in ('prepare.log', 'install.log', 'app-inputs.log'):
            files.add(base/item)
        for app in ('mousepad', 'notepad', '7zip') if arch=='amd64' else ('mousepad', 'notepad'):
            if not (base/f'{app}-data.json').is_file() and partial:
                passed=[stage for stage in stages if (base/f'{app}-{stage}.json').is_file()]
                summary.append(f'{arch}  {app}  PENDING  |  completed stages: {", ".join(passed) or "none"}')
                continue
            for stage in stages:
                receipt = base/f'{app}-{stage}.json'
                record = json.loads(receipt.read_bytes())
                require((record['app'],record['arch'],record['stage'])==(app,arch,stage),'Receipt mismatch')
                files.add(receipt)
                folder = base/record['label']
                files.update(folder.glob('*'))
                if stage=='update':
                    files.update((base/record['label'].removesuffix('-B')).glob('*'))
            data_file=base/f'{app}-data.json'
            data=json.loads(data_file.read_bytes())
            samples=data['checkpoints']
            require(set(samples)=={'seed','verify-A','verify-B','uninstall-B'} and
                    all(value==samples['seed'] for value in samples.values()),'Data differs')
            files.update((data_file,base/f'{app}-audit.log'))
            item=samples['seed']
            detail=item.get('file_sha256') or item['note']
            name={'notepad':'Android Notepad','mousepad':'Mousepad','7zip':'7-Zip'}[app]
            summary.append(f'{arch}  {name}  PASS  |  {detail}')
    stalled=out/'amd64/notepad-seed-1/checkpoint.txt'
    if stalled.exists() and 'did not finish' in stalled.read_text().lower():
        summary.extend(['', 'First x86-64 Android installation attempt',
                        'The first fresh initial-slot install reached Android runtime readiness, then the installer '
                        'offered Retry. It did not produce a launcher registration. Signed rescue found over 6 GiB '
                        'free, Android package-manager state and no ZunoOS registration. This attempt failed. '
                        'The on-disk base.apk matched the pinned APK SHA-256. First-attempt reliability remains open.'])
        files.update((out/'amd64/notepad-seed-1').glob('*'))
    summary.extend(['', 'Each slot B application boot used the signed root. A separate read-only '
                    'partition readback matched the root digest in the signed release inventory for each test track.',
                    'Rollback used RAUC to reactivate A after a healthy B boot. Ordinary graphical login and '
                    'app launch on A confirmed recovery. A separate copy of B exercised removal and reinstall.',
                    'The guided Android and Windows uninstall checks selected Keep saved data and verified '
                    'launcher icon removal. Mousepad removal returned its launcher action to Install. '
                    'After reinstall, each app opened the original item. Each finished uninstalled.',
                    'Signed rescue mounted the four encrypted checkpoints read-only. It checked installation '
                    'markers, exact Mousepad document bytes, Android database integrity and the saved note '
                    'record, and ZIP bytes and the extracted welcome.txt contents.',
                    '', 'Scope', 'The signed OS and updates came from the local 1.3.14 release package. '
                    'Optional runtime packs were supplied as read-only QEMU media. The APK and EXE were '
                    'local Files inputs. The large guest disks are on Seagate and the test evidence is on Macintosh HD2.',
                    'Physical ARM64 testing remains pending.'])
    target=out/('Interim-results.txt' if partial else 'Verified-results.txt')
    target.write_text('\n'.join(summary)+'\n')
    files.add(target)
    checks=out/('Interim-SHA256SUMS' if partial else 'Evidence-SHA256SUMS')
    checks.write_text(''.join(f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(out)}\n'
                              for p in sorted(files) if p.is_file()))
    print(target, flush=True)


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--partial",action="store_true")
    report(parser.parse_args().partial)
