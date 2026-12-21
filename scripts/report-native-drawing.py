"""Reconcile Drawing's lifecycle, pixel readback and footprint across architectures."""
import json
from pathlib import Path
import runpy
from statistics import median
from PIL import Image

suite=runpy.run_path(str(Path(__file__).with_name('test-native-drawing.py')))
out,sha=suite['out'],suite['sha']
measurements={}
lines=['Drawing 1.0.2-1 | ZunoOS native application qualification','',
       'QEMU architecture | Installed disk MiB | Idle PSS after save / reopen MiB | Idle RSS after save / reopen MiB']
for arch in ('amd64','arm64'):
    folder=out/arch
    assert f'Package: drawing Version: 1.0.2-1 Architecture: {arch} ' in (folder/'debian-packages.txt').read_text()
    root_hash,pack_hash=sha(folder/'root.squashfs'),sha(folder/'drawing.squashfs')
    phases={}
    for phase,shot,actions in [('install','saved-image',['install','launch']),('reopen','reopened-image',['launch','remove'])]:
        receipt=(folder/f'{phase}-accepted.json').resolve(strict=True)
        d=receipt.parent
        r=json.loads(receipt.read_bytes())
        rt=json.loads((d/'runtime.json').read_bytes())
        assert r['root_sha256']==root_hash and r['package_sha256']==pack_hash
        assert r['architecture']==rt['architecture']==arch and r['phase']==phase
        assert (rt['guest_vcpus'],rt['guest_memory_mib'])==(2,1536)
        assert sha(d/'desktop.serial.log')==rt['serial_sha256']
        log=(d/'desktop.serial.log').read_bytes()
        pos=0
        for act in actions:
            marker=f'ZUNO_NATIVE_DRAWING {act}'.encode()
            pos=log.index(marker,pos)+len(marker)
        for name,expected in [('blank-canvas',False),(shot,True)]:
            capture=d/(name+'.png')
            assert sha(capture)==rt['screenshots'][name]['png_sha256']
            with Image.open(capture) as img:assert suite['contains_mark'](img)==expected
        assert len(r['idle_samples'])==5
        for k in ('pss','rss'):
            assert median(sum(p[k+'_kib'] for p in sample) for sample in r['idle_samples'])==r['idle_group_'+k+'_kib']
        r['evidence']=str(d.relative_to(out))
        phases[phase]=r
    a,b=phases['install'],phases['reopen']
    assert a['boot_id']!=b['boot_id'] and a['state_uuid']==b['state_uuid']
    assert a['file_sha256']==b['file_sha256']==b['after_remove_sha256']
    assert a['pixel_sha256']==b['pixel_sha256'] and a['document']==b['document']
    assert a['installed_allocated_bytes']>=(folder/'drawing.squashfs').stat().st_size
    mem=[' / '.join(f"{r['idle_group_'+k+'_kib']/1024:.2f}" for r in (a,b)) for k in ('pss','rss')]
    lines.append(f"{arch} | {a['installed_allocated_bytes']/1048576:.2f} | "+' | '.join(mem))
    measurements[arch]=phases
lines+=['','Both guests installed the optional package from Applications, launched Drawing on Wayland, drew a red Z and saved a PNG. After a full shutdown, each guest booted from the same encrypted state without installation media. Drawing opened to a blank canvas, then reopened the original PNG. The shape matched onscreen and in the decoded PNG. The file and decoded pixels matched their original SHA-256 hashes. Each guest removed Drawing through Applications, verified its service and mount were inactive, and read back the retained file.',
        '', 'Disk measures allocated bytes for the installed compressed package including its dependencies. PSS apportions shared pages. RSS counts resident pages per process. Idle RAM is the median of five application process-group samples two seconds apart with the image open. Both QEMU guests used two vCPUs and 1536 MiB RAM.',
        '', 'The initial package drew and saved a PNG on ARM64, but the toolbox showed placeholder icons. Revision 2 adds the Debian SVG loader to the optional package and generates its GdkPixbuf loader cache against the combined app and base libraries. The measurements above are for revision 2.',
        '', 'Environment: unsigned ZunoOS engineering images derived from the signed 1.3.6 candidate and minimal Debian 13 (Trixie). Physical ARM64 qualification pending.']
for arch,phases in measurements.items():
    r=phases['install']
    lines.extend(['',arch+'  '+r['document'], 'PNG SHA-256 '+r['file_sha256'],'Decoded RGBA SHA-256 '+r['pixel_sha256']])
(out/'Verification.txt').write_text('\n'.join(lines)+'\n')
(out/'verified-results.json').write_text(json.dumps(dict(app='Drawing',version='1.0.2-1',architectures=measurements,physical_arm64='pending'),indent=2)+'\n')
