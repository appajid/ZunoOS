"""Verify installer boot, clean desktop and staged GitHub records before release."""
import configparser
import json
import runpy
import subprocess
import sys
from pathlib import Path

release=runpy.run_path(str(Path(__file__).with_name('release-1316-assets.py')))
work,out,digest,proof,require,repo,url=(release[k] for k in ('work','out','digest','proof','require','repo','url'))


def verify_media(arch):
    base=json.loads((out/(arch+'.json')).read_text())
    test=json.loads((out/arch/'result.json').read_text())
    manifest=configparser.ConfigParser()
    manifest.read(work/arch/'update-manifest.raucm')
    require(digest(work/arch/'update-manifest.raucm')==proof[arch]['manifest_sha256'] and
            test['arch']==arch and test['proof']==proof[arch] and base['architecture']==arch and
            test['root']['prefix_sha256']==manifest['image.rootfs']['sha256'],'Root and manifest verification')
    installer=(out/(arch+'-installer.log')).read_text(errors='replace')
    require('PACKAGED_INSTALLER_VERIFIED' in installer and 'Kernel panic' not in installer,'Installer verification')
    for phase,slot in [('first','A version=1.3.10'),('first-B','B version=1.3.16')]:
        text=(out/arch/phase/'boot.log').read_text(errors='replace')
        require('HEALTHY slot='+slot in text and 'reboot: Power down' in text and
                not any(m in text for m in ('Kernel panic','Oops:','HEALTH_FAILED')),'Boot '+slot)
        if phase=='first':
            for m in ('ZUNO_UPDATE_UI SUBMITTED','ZUNO_TRUST VERIFIED manifest_sha256='+proof[arch]['manifest_sha256']+
                      ' payload_verity=1','INSTALL_WORKER_COMPLETE verified_exit=0','ZUNO_UPDATE_UI READY'):
                require(m in text,m)
    return [arch+'   PASS', '  Base installer    '+base['asset'],'  Compressed SHA    '+base['compressed_sha256'],
            '  Raw image SHA     '+base['uncompressed_sha256'],'  Signed update     '+test['asset'],
            '  Update SHA        '+proof[arch]['bundle_sha256'],'  Root B SHA        '+test['root']['prefix_sha256'],'']


def report(public):
    lines=['ZunoOS 1.3.16 Managed Alpha   |   QEMU test installers','13 December 2026','',
           'Both installers passed template verification in QEMU. The uncompressed',
           'images matched the signed 1.3.14 package index. From a frozen clean',
           'installation of the same 1.3.10 template, the desktop picker installed',
           'the signed 1.3.16 update from A to B. Both guests reported healthy B',
           'after reboot. Readback matched the signed root image on each platform.',
           'This run reused clean desktops. It did not provision new blank disks.','']
    for arch in ('amd64','arm64'):
        lines.extend(verify_media(arch))
    signed=work/'signed-tests'
    subprocess.run(['shasum','-a','256','--quiet','-c','Evidence-SHA256SUMS'],cwd=signed,check=True)
    require((signed/'Verified-results.txt').read_text().count('   PASS')==2,'Rollback report')
    expected=json.loads((out/'expected-assets.json').read_text())
    require(len(expected)==6 and 'sha256:'+digest(out/'SHA256SUMS')==expected['SHA256SUMS']['digest'],'Local assets')
    for name in (['draft','public'] if public else ['draft']):
        gh=json.loads((out/(name+'-github.json')).read_text())
        require(gh['draft']==(name=='draft') and gh['prerelease'] and
                {a['name']:{'size':a['size'],'digest':a['digest']} for a in gh['assets']}==expected,'Uploaded assets')
    print('Installer, update, rollback and GitHub checks passed')
    if not public:
        return
    notes=(repo/'docs/ZunoOS-1.3.16-QEMU-Prerelease.md').read_bytes()
    (out/'Prerelease.md').write_bytes(notes)
    lines += [url,'Six GitHub release assets matched by name, size and SHA-256.',
              'SHA256SUMS   '+digest(out/'SHA256SUMS'),'No separately signed 1.3.16 release index.',
              'The read-only rescue disk prevents a writable boot-time filesystem check.',
              'Signed template verification completed. No disk repair was attempted.',
              'Optional app runtimes and test data were excluded. The earlier x86-64',
              'panic remains open. Physical ARM64 testing remains pending.',
              'See ../signed-tests/Verified-results.txt for the separate Notepad tests.',
              'Signed test evidence list SHA-256   '+digest(signed/'Evidence-SHA256SUMS')]
    (out/'Verified-results.txt').write_text('\n'.join(lines)+'\n')
    sums=out/'Evidence-SHA256SUMS'
    files=sorted(p for p in out.rglob('*') if p.is_file() and not p.is_symlink() and p!=sums and p.name!='.DS_Store')
    sums.write_text(''.join(f'{digest(p)}  {p.relative_to(out)}\n' for p in files))
    subprocess.run(['shasum','-a','256','--quiet','-c',sums.name],cwd=out,check=True)
    print(len(files),'files verified',digest(sums))


if __name__=='__main__':
    report(sys.argv[1]=='public')
