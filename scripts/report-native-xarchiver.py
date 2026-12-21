"""Cross-check the first and second guest boots and summarize Xarchiver's native footprint."""
import json
from pathlib import Path
import runpy
from statistics import median

suite = runpy.run_path(str(Path(__file__).with_name('test-native-xarchiver.py')))
out, sha = suite['out'], suite['sha']
rows = {}
lines = ['Xarchiver 1:0.5.4.25-2 | ZunoOS native ZIP archive qualification', '',
         'Architecture | Installed package (MiB) | Idle PSS save / reopen (MiB) | Idle RSS save / reopen (MiB)']
for arch, machine in [('amd64',62), ('arm64',183)]:
    folder = out / arch
    assets = out / 'artifacts' / arch
    receipts = {}
    original=json.loads((suite['build']/'native-geany-r1'/arch/'install-accepted.json').read_bytes())
    package_digest = sha(assets / 'xarchiver.squashfs')
    assert f'Package: xarchiver Version: 1:0.5.4.25-2 Architecture: {arch} ' in (assets/'debian-packages.txt').read_text()
    for phase, label in [('install','saved-archive'), ('reopen','reopened-archive')]:
        path = (folder / f'{phase}-accepted.json').resolve(strict=True)
        r = json.loads(path.read_bytes())
        runtime = json.loads((path.parent/'runtime.json').read_bytes())
        assert runtime['architecture']==r['architecture']==arch and r['phase']==phase
        assert runtime['slot']=='A' and runtime['guest_memory_mib']==1536 and runtime['guest_vcpus']==2
        assert r['package_sha256']==package_digest and r['root_sha256']==(assets/'root.sha256').read_text().split()[0]
        assert r['member_sha256']==original['saved_sha256'] and r['elf_machine']==machine
        assert r['member']==Path(original['document']).name and r['member_bytes']>0 and r['zip_bytes']>r['member_bytes']
        log = path.parent/'desktop.serial.log'
        assert sha(log)==runtime['serial_sha256']
        serial = log.read_bytes()
        offset=0
        actions = ['install','launch'] if phase=='install' else ['launch','remove']
        for marker in ['HEALTHY slot=A version=1.3.8']+['ZUNO_NATIVE_XARCHIVER '+name for name in actions]+['reboot: Power down']:
            offset=serial.index(marker.encode(),offset)+len(marker)
        labels=['installed-launcher','launched',label]
        if phase=='reopen': labels.append('removed-launcher')
        for screen in labels:
            assert sha(path.parent/(screen+'.png'))==runtime['screenshots'][screen]['png_sha256']
        samples=r['idle_samples']
        assert len(samples)==5 and all(any(p['name']=='xarchiver' for p in sample) for sample in samples)
        for kind in ('pss','rss'):
            assert r['idle_group_'+kind+'_kib']==median(sum(p[kind+'_kib'] for p in sample) for sample in samples)
        receipts[phase]=r
        r['evidence']=str(path.parent.relative_to(out))
    a,b=receipts['install'],receipts['reopen']
    assert a['boot_id']!=b['boot_id'] and a['state_uuid']==b['state_uuid']
    assert a['document']==b['document'] and a['saved_sha256']==b['saved_sha256']==b['after_remove_sha256']
    assert a['package_bytes']==(assets/'xarchiver.squashfs').stat().st_size
    mem=[' / '.join(f"{r['idle_group_'+k+'_kib']/1024:.2f}" for r in (a,b)) for k in ('pss','rss')]
    lines.append(f"{arch} | {a['installed_allocated_bytes']/1048576:.2f} | "+' | '.join(mem))
    rows[arch]=receipts
lines+=['', 'On separate QEMU guests, Applications installed and launched Xarchiver as the desktop user on Wayland. Xarchiver created a ZIP containing the previously saved shell script. The guests powered down and cold-booted with their original encrypted state and without installation media. Xarchiver reopened the archive and displayed the member. The checker decompressed the member, validated its ZIP CRC and compared its SHA-256 to the original script. It repeated these content checks after uninstall, and verified the app service and package mount were inactive.',
        '', 'Disk measures allocated blocks for the installed compressed package including dependencies and ZIP tools. Idle RAM is the median of five application service-group measurements at two-second intervals with the archive open. PSS apportions shared pages. RSS counts the resident pages of each process. Each guest had two vCPUs and 1536 MiB RAM.',
        '', 'At 1024 x 768 the lower part of the New Archive dialog is clipped. ZIP format selection by keyboard worked. The measured user workflow covers creating and reopening ZIP archives with one file. These unsigned engineering images derive from the signed 1.3.8 candidate. Large VM and build artifacts are on Seagate. Logs, screenshots, receipts and this report are on Macintosh HD2. Physical ARM64 testing pending.']
lines += ['', 'Earlier trials exposed test-driver problems recognizing GTK labels and targeting the file-add control. The accepted runs select ZIP by keyboard, use the Add Files toolbar control and require the saved member name to appear in the archive window. One x86-64 trial also timed out at the desktop login before app installation. Its log is retained separately.']
for arch,receipts in rows.items():
    r=receipts['reopen']
    lines+=['', arch+' '+r['document'], 'ZIP SHA-256 after uninstall '+r['after_remove_sha256'], 'Member '+r['member']+' SHA-256 '+r['member_sha256']]
(out/'verified-results.json').write_text(json.dumps(dict(app='Xarchiver',version='1:0.5.4.25-2',architectures=rows,physical_arm64='pending'),indent=2)+'\n')
(out/'Verification.txt').write_text('\n'.join(lines)+'\n')
