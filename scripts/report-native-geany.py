"""Cross-check the first and second guest boots and summarize Geany's native footprint."""
import hashlib
import json
from pathlib import Path
import runpy
from statistics import median

suite = runpy.run_path(str(Path(__file__).with_name('test-native-geany.py')))
out, sha = suite['out'], suite['sha']
rows = {}
lines = ['Geany 2.0-2 | ZunoOS native code editor qualification', '',
         'Architecture | Installed package (MiB) | Idle PSS save / reopen (MiB) | Idle RSS save / reopen (MiB)']
for arch, machine in [('amd64',62), ('arm64',183)]:
    folder = out / arch
    assets = out / 'artifacts' / arch
    receipts = {}
    expected = {hashlib.sha256((suite['program']+ending).encode()).hexdigest() for ending in ('','\n')}
    package_digest = sha(assets / 'geany.squashfs')
    assert f'Package: geany Version: 2.0-2 Architecture: {arch} ' in (assets/'debian-packages.txt').read_text()
    for phase, label in [('install','saved-source'), ('reopen','reopened-source')]:
        path = (folder / f'{phase}-accepted.json').resolve(strict=True)
        r = json.loads(path.read_bytes())
        runtime = json.loads((path.parent/'runtime.json').read_bytes())
        assert runtime['architecture']==r['architecture']==arch and r['phase']==phase
        assert r['package_sha256']==package_digest and r['root_sha256']==(assets/'root.sha256').read_text().split()[0]
        assert r['answer']==624 and r['saved_sha256'] in expected and r['elf_machine']==machine
        log = path.parent/'desktop.serial.log'
        assert sha(log)==runtime['serial_sha256']
        serial = log.read_bytes()
        offset=0
        actions = ['install','launch'] if phase=='install' else ['launch','remove']
        for marker in ['HEALTHY slot=A version=1.3.7']+['ZUNO_NATIVE_GEANY '+name for name in actions]+['reboot: Power down']:
            offset=serial.index(marker.encode(),offset)+len(marker)
        labels=['installed-launcher','launched',label]
        if phase=='reopen': labels.append('removed-launcher')
        for screen in labels:
            assert sha(path.parent/(screen+'.png'))==runtime['screenshots'][screen]['png_sha256']
        samples=r['idle_samples']
        assert len(samples)==5 and all(any(p['name']=='geany' for p in sample) for sample in samples)
        for kind in ('pss','rss'):
            assert r['idle_group_'+kind+'_kib']==median(sum(p[kind+'_kib'] for p in sample) for sample in samples)
        receipts[phase]=r
        r['evidence']=str(path.parent.relative_to(out))
    a,b=receipts['install'],receipts['reopen']
    assert a['boot_id']!=b['boot_id'] and a['state_uuid']==b['state_uuid']
    assert a['document']==b['document'] and a['saved_sha256']==b['saved_sha256']==b['after_remove_sha256']
    assert a['package_bytes']==(assets/'geany.squashfs').stat().st_size
    mem=[' / '.join(f"{r['idle_group_'+k+'_kib']/1024:.2f}" for r in (a,b)) for k in ('pss','rss')]
    lines.append(f"{arch} | {a['installed_allocated_bytes']/1048576:.2f} | "+' | '.join(mem))
    rows[arch]=receipts
lines+=['', 'Each guest installed the optional Geany package in Applications, launched its architecture-native ELF as the desktop user on Wayland, and saved a shell script in encrypted user storage. The first guest session shut down fully. On the next boot the installer media was detached. Geany reopened the same source, changed its calculation from 624 to 625, then restored the original file bytes. After uninstall the app service and package mount were inactive. The original file still executed with the expected value of 624.',
        '', 'Disk measures guest filesystem blocks allocated to the compressed optional package including dependencies. RAM is the median of five idle application service-group samples taken two seconds apart while the saved source was open. PSS apportions shared pages and RSS counts each process’s resident pages. Both QEMU guests used two vCPUs and 1536 MiB RAM.',
        '', 'The unsigned engineering roots were derived from the signed ZunoOS 1.3.7 candidate. Build artifacts and VM overlays are on Seagate. Test logs, screenshots, receipts and this report are on Macintosh HD2. Physical ARM64 testing pending.']
lines.extend(['', 'The first ARM64 trial saved Python source in Geany, but the minimal guest had no system Python interpreter to execute it. The measured trials use a shell script that runs with the existing /bin/sh. On the first reopen attempt on each architecture, Geany displayed the source but keyboard focus remained outside the text buffer. The test now clicks inside the editor after opening the file. Reopen retries started from the original saved disks.'])
for arch,receipts in rows.items():
    r=receipts['reopen']
    lines+=['', arch+' '+r['document'], 'Source SHA-256 after uninstall '+r['after_remove_sha256']]
(out/'verified-results.json').write_text(json.dumps(dict(app='Geany',version='2.0-2',architectures=rows,physical_arm64='pending'),indent=2)+'\n')
(out/'Verification.txt').write_text('\n'.join(lines)+'\n')
