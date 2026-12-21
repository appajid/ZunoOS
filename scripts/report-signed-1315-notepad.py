"""Check the end-to-end disk lineage, trust logs, root hashes and Notepad state."""
from pathlib import Path
import configparser
import hashlib
import json
import os
import runpy
import shutil
import subprocess

scripts=Path(__file__).resolve().parent
run=runpy.run_path(str(scripts/'check-signed-1315-notepad.py'))
logs,disks,work,sha,read,require,pin=(run[k] for k in ('logs','disks','work','sha','read','require','pin'))
visible=run['retention']['visible']


def inspect(arch):
    out=logs/arch
    folder=disks/arch
    record=read(out/'baseline.json')
    note=record['note']
    proof=record['proof']
    roots=read(out/'roots.json')
    packet=work/'Offline-Signing/signing-request.json'
    manifest=work/arch/'update-manifest.raucm'
    cms=work/'public-signatures'/(arch+'-update.cms')
    require(sha(packet)==pin and sha(cms)==proof['cms_sha256'] and
            sha(manifest)==proof['manifest_sha256']==read(packet)['inputs'][arch+'-update-manifest.raucm'],'Pinned request')
    cfg=configparser.ConfigParser()
    cfg.read(manifest)
    require(roots['B']==record['root'] and roots['A']['prefix_sha256']==cfg['image.rootfs']['sha256']
            and cfg['update']['version']=='1.3.15','Final slot hashes')
    db=read(out/'note-records.json')
    require(set(db)=={'seed','staged','updated','restored'} and db['seed']['note']==note and
            all(d==db['seed'] for d in db.values()),'Notepad row continuity')
    row_sha=hashlib.sha256(json.dumps(db['seed']['records'],separators=(',',':')).encode()).hexdigest()
    parent=Path(record['source'])
    for stage in ('install','updated','select-B','restored'):
        disk=folder/(stage+'.qcow2')
        info=json.loads(subprocess.check_output(['qemu-img','info','--output=json',disk]))
        require(Path(info['full-backing-filename']).resolve()==parent.resolve() and
                not disk.stat().st_mode & 0o222,'Disk ancestry '+stage)
        parent=disk
        path=out/stage/('control.log' if stage=='select-B' else 'boot.log')
        text=path.read_text(errors='replace')
        identity='B version=1.3.14' if stage in ('install','restored') else 'A version=1.3.15'
        require(text.count('ZUNO_M9 GRUB_SELECT')==1 and 'HEALTHY slot='+identity in text and
                'reboot: Power down' in text and 'HEALTH_FAILED' not in text and
                'Kernel panic' not in text and 'startup deadline reached' not in text,'Clean boot '+stage)
        if stage=='select-B':
            require('GRUB_ORIGINAL_RESTORED' in text and 'ORDER=B A' in text,'Operator selection')
            continue
        require('debug-shell.service' not in text and 'systemd.debug_shell=' not in text,'Ordinary desktop')
        if stage=='install':
            for marker in ['ZUNO_UPDATE_UI SUBMITTED','INSTALL_WORKER_BEGIN active=B',
                           'ZUNO_TRUST VERIFIED manifest_sha256='+proof['manifest_sha256']+' payload_verity=1',
                           'INSTALL_WORKER_COMPLETE verified_exit=0','ZUNO_UPDATE_UI READY']:
                require(marker in text,marker)
        else:
            require('ZUNO_ANDROID_TABLET' in text and 'ZUNO_APK_LAUNCHED' in text and
                    'ZUNO_APK_START task=install' not in text,'Reopen from icon')
            visible(out/stage/'opened.png',note,(345,120,997,235))
    require((out/'notepad-audit.log').read_text(errors='replace').count('POINT_OPEN')>=4,'Disk reads')
    return [arch+'   PASS',f'  Note       {note}', '  Note records SHA-256   '+row_sha,
            '  Public CMS SHA-256     '+sha(cms),'  Manifest SHA-256       '+sha(manifest),
            '  Signed bundle SHA-256  '+proof['bundle_sha256'],'  A root SHA-256         '+roots['A']['prefix_sha256'],
            '  B partition SHA-256    '+roots['B']['partition_sha256'],
            '  Reading panes          '+arch+'/updated/opened.png and '+arch+'/restored/opened.png','']


def main():
    os.umask(0o077)
    report=['ZunoOS 1.3.15 Managed Alpha  |  Signed desktop update and operator rollback',
            '12 December 2026  |  QEMU','',
            'Each test started with the saved note from the signed 1.3.14 slot B cold boot.',
            'The original disks stayed read-only. The desktop picker staged the signed',
            'update on A. Notepad opened from its icon in tablet layout after booting',
            '1.3.15 A and again after selecting 1.3.14 B and rebooting. No reinstall',
            'or note recreation was part of either transition. Each Notepad VM used',
            'four vCPUs and 4096 MiB RAM.','',
            'The enrolled update certificate passed chain and revocation checks.',
            'Both CMS signatures authenticated the exact reviewed manifests.',
            'Each guest verified its manifest and payload verity tree before installing.',
            'Signing request SHA-256  '+pin,'']
    for arch in ('amd64','arm64'):
        report.extend(inspect(arch))
    report.extend(['Checks and limits',
                   'The reading pane was checked separately from the note list. Signed 1.3.14',
                   'rescue mounted four encrypted checkpoints read-only per architecture.',
                   'SQLite integrity checks passed. The saved content and metadata rows matched',
                   'before staging, after staging, after the update and after rollback.',
                   'Row digests cover compact JSON of the matched SQLite rows.',
                   'The full original B partition was unchanged. A matched the signed root bytes.',
                   'A temporary console on a separate child disk selected B through RAUC.',
                   'The original boot configuration was restored before the ordinary desktop boot.',
                   'This exercise covers operator rollback. Automatic failed-boot rollback,',
                   'physical ARM64 and the earlier x86-64 pre-signing panic remain open.',
                   'Test disks and large bundles are on Seagate. The labels refer to these disks only.'])
    (logs/'Verified-results.txt').write_text('\n'.join(report)+'\n')
    for name in ('signed-bundle-verification.json','Offline-Signing/signing-request.json',
                 'public-signatures/arm64-update.cms','public-signatures/amd64-update.cms',
                 'Offline-Signing/amd64-update-manifest.raucm','Offline-Signing/arm64-update-manifest.raucm'):
        shutil.copyfile(work/name,logs/Path(name).name)
    sums=logs/'Evidence-SHA256SUMS'
    files=sorted(p for p in logs.rglob('*') if p.is_file() and not p.is_symlink() and p!=sums and p.name!='.DS_Store')
    sums.write_text(''.join(f'{sha(p)}  {p.relative_to(logs)}\n' for p in files))
    subprocess.run(['shasum','-a','256','--quiet','-c',sums.name],cwd=logs,check=True)
    print(len(files),'verified',sha(sums))


if __name__=='__main__':
    main()
