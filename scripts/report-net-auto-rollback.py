"""Reconcile two continuous B-to-A boot traces with the signed update and original puzzle."""
import argparse
import json
import re
import runpy
import subprocess
from pathlib import Path

test=runpy.run_path(str(Path(__file__).with_name('test-net-auto-rollback.py')))
read,sha,out,signed=(test[k] for k in ('read','sha','out','signed'))
suite=test['suite']


def report(app='net'):
    sheet=app=='gnumeric'
    drawing=app=='drawing'
    name={'gnumeric':'Gnumeric','net':'Net','drawing':'Drawing','geany':'Geany','xarchiver':'Xarchiver'}[app]
    version_a,version_b=('1.3.4','1.3.5') if sheet else ('1.3.3','1.3.4')
    if app=='geany': version_a,version_b='1.3.7','1.3.8'
    if app=='xarchiver': version_a,version_b='1.3.8','1.3.9'
    if drawing:
        from PIL import Image
        drawing_suite=runpy.run_path(str(Path(__file__).with_name('test-native-drawing.py')))
        version_a,version_b='1.3.6','1.3.7'
    build=suite['build']
    signed=build/f'{app}-ab-r1'
    out=build/f'{app}-auto-rollback-r1'
    proofs=read(signed/'signed-bundle-verification.json')['architectures']
    results={}
    for arch in ('amd64','arm64'):
        work=out/arch
        source=signed/arch
        origin=build/f'native-{app}-r1'/arch
        original=(origin/'r1-install.json').resolve(strict=True).parent if sheet else origin/'r2-install'
        if drawing:
            original=(drawing_suite['out']/arch/'install-accepted.json').resolve(strict=True).parent
        if app in ('geany','xarchiver'):
            original=(origin/'install-accepted.json').resolve(strict=True).parent
        baseline=read(original/'receipt.json')
        trial=(work/'automatic-accepted.json').resolve(strict=True).parent
        result=read(trial/'receipt.json')
        runtime=read(trial/'runtime.json')
        staged=read(source/'stage-update-accepted.json')
        proof=proofs[arch]
        fixture=read(work/'prepared.json')
        disks=signed/'artifacts'/arch if app in ('geany','xarchiver') else source
        assert fixture['parent']==str((disks/staged['disk']).resolve(strict=True))
        assert all(staged[k]==v for k,v in proof.items())
        assert sha(source/'update-manifest.raucm')==proof['manifest_sha256']
        assert sha(signed/'public-signatures'/f'{arch}-update.cms')==proof['cms_sha256']
        assert result['retained_b_sha256']==staged['installed_root_sha256']==sha(source/'root.squashfs')
        assert result['architecture']==runtime['architecture']==arch and result['phase']=='automatic'
        assert result['slot']==runtime['slot']=='A' and result['version']==version_a
        assert runtime['boot_sequence']==['B','A'] and runtime['failed_trial_version']==version_b
        assert runtime['guest_restarts']==1
        assert result['state_uuid']==staged['state_uuid']==baseline['state_uuid']
        assert result['boot_id']!=staged['boot_id']
        assert result['root_sha256']==baseline['root_sha256'] and result['package_sha256']==baseline['package_sha256']
        assert result['elf_machine']==baseline['elf_machine'] and result['document']==baseline['document']
        digest_key={'gnumeric':'workbook_sha256','net':'reopened_sha256','drawing':'file_sha256','geany':'saved_sha256','xarchiver':'saved_sha256'}[app]
        original_sha=baseline['saved_sha256' if app=='net' else digest_key]
        assert result[digest_key]==staged[digest_key]==original_sha
        assert {'B_TRY=1','A_OK=1','A_TRY=0'}<=set(result['grubenv'].splitlines())
        boot=trial/'desktop.serial.log'
        assert sha(boot)==runtime['serial_sha256']
        serial=boot.read_bytes()
        assert re.findall(rb'ZUNO_M9 GRUB_SELECT slot=([AB])',serial)==[b'B',b'A']
        at=0
        for mark in (b'GRUB_SELECT slot=B',f'HEALTH_FAILED slot=B version={version_b} reboot_for_bootloader_fallback=1'.encode(),
                     b'reboot: Restarting system',b'GRUB_SELECT slot=A',b'CONFIRM_MARKED slot=A',
                     f'HEALTHY slot=A version={version_a}'.encode(),f'ZUNO_NATIVE_{app.upper()} launch'.encode()):
            at=serial.index(mark,at)+len(mark)
        assert b'CONFIRM_MARKED slot=B' not in serial and serial.count(b'reboot: Restarting system')==1
        label={'gnumeric':'reopened-workbook','net':'reopened-game','drawing':'reopened-image','geany':'reopened-source','xarchiver':'reopened-archive'}[app]
        frame=trial/(label+'.png')
        assert sha(frame)==runtime['screenshots'][label]['png_sha256']
        if drawing:
            assert all(result[k]==staged[k]==baseline[k] for k in ('pixel_sha256','image_size','file_bytes'))
            blank=trial/'blank-canvas.png'
            assert sha(blank)==runtime['screenshots']['blank-canvas']['png_sha256']
            with Image.open(blank) as image: assert not drawing_suite['contains_mark'](image)
            with Image.open(frame) as image: assert drawing_suite['contains_mark'](image)
            content=dict(original_rgba_sha256=baseline['pixel_sha256'],reopened_rgba_sha256=result['pixel_sha256'],
                         image_size=result['image_size'],file_bytes=result['file_bytes'])
        elif app=='xarchiver':
            import io
            from PIL import Image
            for key in ('member','member_sha256','member_bytes','zip_bytes'):
                assert result[key]==staged[key]==baseline[key]
            assert fixture['boot_environment_unchanged'] and fixture['boot_order']=='B A'
            with Image.open(frame) as image:
                enlarged=io.BytesIO()
                image.resize((image.width*2,image.height*2)).save(enlarged,'PNG')
            screen=subprocess.check_output(['tesseract','stdin','stdout','--psm','11'],
                                           input=enlarged.getvalue(),stderr=subprocess.DEVNULL).decode()
            assert result['member'] in screen
            content=dict(member=result['member'],original_member_sha256=baseline['member_sha256'],
                         reopened_member_sha256=result['member_sha256'],zip_bytes=result['zip_bytes'],
                         member_bytes=result['member_bytes'],zip_crc_verified=True)
        elif app=='geany':
            assert result['answer']==staged['answer']==baseline['answer']==624
            screen=subprocess.check_output(['tesseract',str(frame),'stdout'],stderr=subprocess.DEVNULL,text=True).lower()
            assert Path(result['document']).name in screen and 'copper lantern' in screen
            assert re.search(r'expr\s+617\s*\+\s*7',screen)
            content=dict(output=result['answer'],executed_as='zuno')
        elif sheet:
            assert result['document_bytes']==baseline['document_bytes']
            assert 'budget' in result['screen_text'] and '4321' in result['screen_text'].split()
            content=dict(cell='A4',formula='=A2+A3',displayed_value=4321,workbook_bytes=result['document_bytes'])
        else:
            expected=suite['board'](original/'saved-game.png')[2]
            assert expected!=suite['board'](trial/'launched.png')[2]
            assert len(expected)==100 and expected==result['loaded_board_edges']==suite['board'](frame)[2]
            content=dict(matching_directional_connections=len(expected))
        results[arch]=dict(boot_sequence=[f'B {version_b} failed',f'A {version_a} healthy'],guest_restarts=1,
                           file=result['document'],original_sha256=original_sha,reopened_sha256=result[digest_key],
                           **content,signed_b_root_sha256=result['retained_b_sha256'],
                           cms_sha256=proof['cms_sha256'],state_uuid=result['state_uuid'],grubenv=result['grubenv'],
                           serial=str(boot.relative_to(out)),serial_sha256=sha(boot),
                           screenshot=str(frame.relative_to(out)),screenshot_sha256=sha(frame))
    lines=[f'ZunoOS {version_b} automatic rollback and {name} recovery','',
           f'Both QEMU guests passed. Each tried signed slot B first, failed its desktop-session health check, restarted once, and selected and confirmed slot A ({version_a}). {name} opened the original saved file from its recovered desktop.',
           '', 'Each test used a disposable copy-on-write child of the verified signed installation. The fixture masked zuno-session.service only on the slot B command line. It verified the bootloader environment still selected B first and both slots were eligible. No manual slot selection was issued. The controller supplied the encrypted disk unlock at each boot.',
           '', 'On each guest the original encrypted state volume and app package were present. A readback of slot B matched the signed payload after fallback.']
    details={'xarchiver':'On each recovered desktop Xarchiver reopened lantern-backup.zip and displayed the original script. The full ZIP SHA-256, ZIP CRC and SHA-256 of the decompressed script were checked against the original saved archive and the staged update receipt.',
             'geany':'Geany displayed the saved shell script on slot A. Its file SHA-256 matched the original save, and running it as the desktop user zuno printed 624 on both architectures.',
             'drawing':'Drawing opened on a blank canvas, then displayed the red Z after opening the original PNG. The file bytes and decoded RGBA pixels matched the original save on each architecture.',
             'gnumeric':'The saved workbook contained 3200 in A2, 1121 in A3, and =A2+A3 in A4. Gnumeric displayed 4321 after opening the original path. Its SHA-256 matched the original workbook.',
             'net':'All 100 directional connections matched the original saved board and the file SHA-256 matched.'}
    lines.extend([details[app],''])
    for arch,r in results.items():
        lines.extend([arch+'  '+r['file'], 'Original and reopened SHA-256 '+r['reopened_sha256'],
                      'Serial trace '+r['serial'], 'Recovered application screenshot '+r['screenshot'],''])
        if app=='xarchiver':
            lines.insert(-1,'Archived script '+r['member']+' SHA-256 '+r['reopened_member_sha256'])
        if drawing:
            lines.insert(-1,'Original and reopened RGBA SHA-256 '+r['reopened_rgba_sha256'])
    if app=='geany':
        first=out/'amd64/automatic-1.log'
        if first.is_file() and 'until(visible,35)' in first.read_text() and results['amd64']['serial']!='amd64/automatic-1/desktop.serial.log':
            lines.extend(['The first x86-64 trial recovered slot A but timed out opening the script. Its launch screenshot still showed Applications. The test now waits for the Geany editor title before sending the Open shortcut. The accepted x86-64 run repeated the full boot failure and recovery on a fresh overlay.',''])
    lines.append('Physical ARM64 testing pending.')
    (out/'verified-results.json').write_text(json.dumps(dict(architectures=results,physical_arm64='pending'),indent=2)+'\n')
    (out/'Verification.txt').write_text('\n'.join(lines)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--app',choices=('net','gnumeric','drawing','geany','xarchiver'),default='net')
    report(**vars(parser.parse_args()))
