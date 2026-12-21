"""Check the end-to-end disk lineage, trust logs, root hashes and Notepad state."""
from pathlib import Path
import configparser
import hashlib
import json
import os
import re
import runpy
import shutil
import subprocess

scripts=Path(__file__).resolve().parent
run=runpy.run_path(str(scripts/'check-signed-1316-notepad.py'))
logs,disks,work,sha,read,require,pin=(run[k] for k in ('logs','disks','work','sha','read','require','pin'))
visible=run['retention']['visible']


def inspect(arch):
    out=logs/arch
    folder=disks/arch
    record=read(out/'baseline.json')
    note=record['note']
    proof=run['check_proof'](arch)
    roots=read(out/'roots.json')
    packet=work/'Offline-Signing/signing-request.json'
    manifest=work/arch/'update-manifest.raucm'
    cms=work/'public-signatures'/(arch+'-update.cms')
    require(sha(packet)==pin and sha(cms)==proof['cms_sha256'] and
            sha(manifest)==proof['manifest_sha256']==read(packet)['inputs'][arch+'-update-manifest.raucm'],'Pinned request')
    cfg=configparser.ConfigParser()
    cfg.read(manifest)
    require(roots['A']==record['root'] and roots['B']['prefix_sha256']==cfg['image.rootfs']['sha256']
            and cfg['update']['version']=='1.3.16','Final slot hashes')
    db=read(out/'note-records.json')
    require(set(db)=={'seed','staged','updated','restored'} and db['seed']['note']==note and
            all(d==db['seed'] for d in db.values()),'Notepad row continuity')
    row_sha=hashlib.sha256(json.dumps(db['seed']['records'],separators=(',',':')).encode()).hexdigest()
    launches=[]
    parent=Path(record['source'])
    for stage in ('baseline','install','updated','select-A','restored'):
        disk=folder/(stage+'.qcow2')
        info=json.loads(subprocess.check_output(['qemu-img','info','--output=json',disk]))
        require(Path(info['full-backing-filename']).resolve()==parent.resolve() and
                not disk.stat().st_mode & 0o222,'Disk ancestry '+stage)
        parent=disk
        path=out/stage/('control.log' if stage=='select-A' else 'boot.log')
        text=path.read_text(errors='replace')
        identity='A version=1.3.15' if stage in ('baseline','install','restored') else 'B version=1.3.16'
        require(text.count('ZUNO_M9 GRUB_SELECT')==1 and 'HEALTHY slot='+identity in text and
                'reboot: Power down' in text and 'HEALTH_FAILED' not in text and
                'Kernel panic' not in text and 'Oops:' not in text and 'startup deadline reached' not in text,'Clean boot '+stage)
        if stage=='select-A':
            require('GRUB_ORIGINAL_RESTORED' in text and 'ORDER=A B' in text,'Operator selection')
            continue
        require('debug-shell.service' not in text and 'systemd.debug_shell=' not in text,'Ordinary desktop')
        if stage=='install':
            for marker in ['ZUNO_UPDATE_UI SUBMITTED','INSTALL_WORKER_BEGIN active=A',
                           'ZUNO_TRUST VERIFIED manifest_sha256='+proof['manifest_sha256']+' payload_verity=1',
                           'INSTALL_WORKER_COMPLETE verified_exit=0','ZUNO_UPDATE_UI READY']:
                require(marker in text,marker)
        else:
            require('ZUNO_ANDROID_TABLET' in text and 'ZUNO_APK_LAUNCHED' in text and
                    'ZUNO_APK_START task=install' not in text,'Reopen from icon')
            def timestamp(event):
                matches=re.findall(r'\[\s*([0-9.]+)\] android-app\[\d+\]: '+event,text)
                require(len(matches)==1,stage+' '+event)
                return float(matches[0])
            elapsed=timestamp('ZUNO_APK_LAUNCHED')-timestamp('ZUNO_APK_START task=launch')
            require(elapsed>0,stage+' launch timing')
            launches.append(f'{stage} {elapsed:.2f}s')
            visible(out/stage/'opened.png',note,(345,120,997,235))
    require((out/'notepad-audit.log').read_text(errors='replace').count('POINT_OPEN')>=4,'Disk reads')
    require(db['seed']==read(run['prior']['retry']['logs']/arch/'note-records.json')['cold'],'Historical saved note')
    return [arch+'   PASS',f'  Note       {note}', '  Note records SHA-256   '+row_sha,
            '  Public CMS SHA-256     '+sha(cms),'  Manifest SHA-256       '+sha(manifest),
            '  Signed bundle SHA-256  '+proof['bundle_sha256'],'  B root SHA-256         '+roots['B']['prefix_sha256'],
            '  A partition SHA-256    '+roots['A']['partition_sha256'],
            '  Android launch         '+', '.join(launches),
            '  Reading panes          '+arch+'/{baseline,updated,restored}/opened.png','']


def main():
    os.umask(0o077)
    report=['ZunoOS Managed Alpha 1.3.16  |  Signed desktop update and operator rollback',
            '13 December 2026  |  x86-64 and ARM64 QEMU','',
            'Both guests started on signed 1.3.15 A and reopened the original Notepad',
            'note in tablet layout. The desktop picker staged the signed update on B.',
            'After booting 1.3.16 B, the same note reopened from the launcher. RAUC',
            'then selected 1.3.15 A on a separate test overlay. The original boot',
            'configuration was restored before rechecking the note on the ordinary',
            'desktop. The app was never reinstalled or the note recreated.','',
            'The enrolled update certificate passed chain and revocation checks.',
            'Both CMS signatures authenticated the exact reviewed manifests.',
            'Each guest verified its manifest and payload verity tree before installing.',
            'Signing request SHA-256  '+pin,'']
    for arch in ('amd64','arm64'):
        report.extend(inspect(arch))
    report.extend(['Launch intervals use the guest log from APK launch request to the',
                   'launched event. Host load varied. These are single observations.',
                   'The ARM64 baseline full-screen OCR misread one letter. The reading',
                   'pane crop, screenshot and database show maple river east.','',
                   'The reading pane was checked separately from the note list. The signed',
                   'rescue environment mounted four encrypted checkpoints read-only per',
                   'architecture. SQLite integrity passed. The original content and metadata',
                   'rows matched before staging, after staging, on B and after rollback.',
                   'All Notepad VMs used four vCPUs and 4096 MiB. The optional Android pack',
                   'and APK were provided separately. Large test files stayed on Seagate.',
                   'The full original A partition was unchanged. B matched the signed root.',
                   'Automatic failed-boot rollback was outside this run. The earlier x86-64',
                   'kernel panic remains unresolved. Physical ARM64 remains pending.'])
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
