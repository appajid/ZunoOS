"""Verify the six uninstall outcomes and record their public evidence."""
import argparse
import json
import io
from pathlib import Path
import runpy
import subprocess
import tempfile
from PIL import Image

scripts=Path(__file__).resolve().parent
lab=runpy.run_path(str(scripts/'provision-fresh-uninstall.py'))
verify=runpy.run_path(str(scripts/'verify-fresh-app-reboots.py'))
sha=lab['support']['sha']


def summary(directories):
    root=lab['reports']
    rows={}
    files=set()
    seeds=set()
    for directory in directories:
        out=root/directory
        record=json.loads((out/'verified.json').read_bytes())
        app, phase, arch=(record[key] for key in ('app','phase','arch'))
        key=(arch,app,phase)
        if key in rows or phase not in ('keep','delete'):
            raise ValueError('Duplicate or invalid outcome')
        seed=out.parent/record['parent']
        seeds.add(seed)
        factory=out.parent/'provision'
        base=json.loads((factory/'verified.json').read_bytes())
        original=Path(base['disk'])
        if base['state_mib']!=6656 or base['profile']!='desktop':
            raise ValueError('Unexpected native profile')
        files.update([factory/'verified.json',factory/'rescue.log'])
        if sha(factory/'rescue.log')!=base['log_sha256']:
            raise ValueError('Provisioning evidence changed')
        verify['ordered'](factory/'rescue.log',['ZUNO_TRUST RESCUE_PIN_VERIFIED','Encrypted state partition: 6656 MiB.',
                 'M12_INSTALL_COMPLETE','ALPHA_RESCUE_ENCRYPTED_IMAGE_AND_BOTH_SLOTS_OK','FRESH_EXPORT_OK','reboot: Power down'])
        with tempfile.TemporaryDirectory() as name:
            header=Path(name)/'gpt.bin'
            subprocess.run(['qemu-img','dd','-f','qcow2','-O','raw','if='+str(original),'of='+str(header),'bs=512','count=34'],
                           check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            for path in (seed,out):
                rec=json.loads((path/'verified.json').read_bytes())
                audit=json.loads((path/'data-audit.json').read_bytes())
                if rec['root_sha256']!=base['root_sha256'] or sha(path/'boot.log')!=rec['log_sha256']:
                    raise ValueError('Boot evidence mismatch')
                if sha(path/audit['log_file'])!=audit['log_sha256'] or audit['personal_sha256']!=base['fixtures']['personal.txt']:
                    raise ValueError('Read-only audit mismatch')
                retained=rec['phase']!='delete'
                if audit['data_retained']!=retained:
                    raise ValueError('Data choice mismatch')
                if app=='7zip':
                    if retained and audit['zip_sha256']!=base['fixtures']['maple.zip'] or not retained and not audit['zip_absent']:
                        raise ValueError('Archive retention mismatch')
                elif bool(audit['matching_tables'])!=retained or rec['note']!=audit['note']:
                    raise ValueError('Note retention mismatch')
                markers=['ZUNO_M9 HEALTHY slot=A version=1.3.10','LOGIN_ACTIVE']
                if path==out:
                    backend='ZUNO_APK_REMOVED' if app=='notepad' else 'ZUNO_WINDOWS REMOVED'
                    markers+=['ZUNO_GUIDED REMOVE_REVIEW',f'{backend} remove-{phase}','ZUNO_GUIDED REMOVED']
                    for label in ('launcher-before','launcher-removed','launcher-refreshed','launcher-reinstalled','review-selected'):
                        files.add(path/(label+'.png'))
                markers+=['ZUNO_GUIDED REVIEW','ZUNO_GUIDED CONFIRMED','ZUNO_GUIDED INSTALLED',
                          'ZUNO_GUIDED APK_ICON' if app=='notepad' else 'ZUNO_GUIDED ICON',
                          'ZUNO_APK_LAUNCHED' if app=='notepad' else 'ZUNO_WINDOWS LAUNCH','reboot: Power down']
                verify['ordered'](path/'boot.log',markers)
                disk=Path(rec['disk'])
                if disk.stat().st_mode & 0o222:
                    raise ValueError('Disk still open for writing')
                verify['unchanged_system_slots'](original,disk,gpt_source=header)
                check=json.loads(subprocess.check_output(['qemu-img','check','--output=json',disk]))
                if any(check.get(k,0) for k in ('corruptions','leaks','check-errors')):
                    raise ValueError('QCOW2 check failed')
                files.update([path/'verified.json',path/'data-audit.json',path/audit['log_file'],path/'boot.log'])
                if app=='notepad':
                    screen=path/({'seed':'saved','keep':'retained-note','delete':'empty-list'}[rec['phase']]+'.png')
                else:
                    screen=path/('archive-opened.png' if retained else 'archive-list.png')
                if app=='notepad' and rec['phase'] in ('seed','keep'):
                    verify['visible'](screen, rec['note'], (345,120,997,235))
                elif app=='notepad':
                    verify['visible'](screen,'no notes found')
                elif retained:
                    with Image.open(screen) as image:
                        rgb=image.convert('RGB')
                        top=next(y for y in range(35,350) if rgb.getpixel((500,y))==(128,128,128))
                        bar=rgb.crop((161,top+100,342,top+119)).resize((724,76))
                        buffer=io.BytesIO()
                        bar.save(buffer,format='PNG')
                    address=subprocess.check_output(['tesseract','stdin','stdout','--psm','6'],input=buffer.getvalue(),
                                                    stderr=subprocess.DEVNULL).lower()
                    if 'maplezip' not in ''.join(c for c in address.decode() if c.isalnum()):
                        raise ValueError('7-Zip did not show the test archive')
                files.add(screen)
        rows[key]=str(out.relative_to(root))
    expected={(a,p,c) for a,p in [('amd64','7zip'),('amd64','notepad'),('arm64','notepad')] for c in ('keep','delete')}
    if rows.keys()!=expected or len(seeds)!=3:
        raise ValueError('Incomplete case matrix')
    data='''ZunoOS Managed Alpha 1.3.10 • Fresh-install guided uninstall
6 December 2026

All six QEMU cases passed on native desktop-profile installations. Both branches
for each app started from the same powered-off installation with a saved fixture.
Files supplied the pinned installer. Each test removed the app through the GUI,
returned to Applications to check that the icon was still absent, reinstalled
through Files, then launched it again using the restored icon.

App / architecture                 Keep data                Delete data
7-Zip 26.06 x64 / x86-64           Original ZIP and member  ZIP absent
Android Notepad 3.0.6 / x86-64     maple river west         Note absent
Android Notepad 3.0.6 / ARM64      maple river east         Note absent

Keep preserved maple.zip byte for byte (SHA-256 '''+base_zip(root)+''') and its
maple.txt member. On Android the saved text was read from the tablet app after
reinstall. Delete produced an empty note list. A separate read-only check of
the powered-off disks verified the ZIP and note outcomes plus the original
SHA-256 of an unrelated personal file in every branch. The SQLite check
searched for the exact note across the application's tables.

Each fresh installer provisioned 6,656 MiB of encrypted state. Both system slots
matched the authenticated 1.3.10 root before the tests. The nine desktop boots in the accepted evidence
used slot A. QEMU disk checks passed, and both system slots inherited every
sector from the fresh installation. Runtime packs were attached read-only.
The test introduced no runtime packages or services.

The first 7-Zip Keep run confirmed the ZIP on disk, but its pointer missed the
archive after the window moved. The repeat run located the actual window and
opened the ZIP in File Manager. The Notepad audit also accounts for the same
note text appearing in both the body and the title metadata.

The newer provisioning and rescue tools remain engineering media. The
guest payload is signed 1.3.10. Signed update and rollback with retained app
data on these larger fresh installations is the next check. Physical ARM64
testing and Beta promotion remain pending. Bulk test disks are on Seagate.

Case evidence on Macintosh HD2
'''+''.join(str(k)+'  '+v+'\n' for k,v in sorted(rows.items()))
    report=root/'Fresh-uninstall-results.txt'
    report.write_text(data)
    files.add(report)
    (root/'Evidence-SHA256SUMS').write_text(''.join(f'{sha(p)}  {p.relative_to(root)}\n' for p in sorted(files)))
    print(report)


def base_zip(root):
    return json.loads((root/'amd64/provision/verified.json').read_bytes())['fixtures']['maple.zip']


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directories',nargs=6)
    summary(parser.parse_args().directories)
