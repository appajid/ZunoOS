"""Summarize the matched cold-start runs for the returning Android app."""
import json
from pathlib import Path
import re
import runpy
import argparse
from statistics import median

qa = runpy.run_path(str(Path(__file__).with_name('report-android-cold-launch.py')))
out = qa['BUILD']/'android-cold-launch-r2'
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--include-packed', action='store_true')
parser.add_argument('--include-bytecode', action='store_true')
args = parser.parse_args()
series = [('amd64','after-1','cold-r3'), ('amd64','control-1','cold-r2'),
          ('amd64','after-2','cold-r3'), ('amd64','control-2','cold-r2'), ('arm64','after-1','cold-r3')]
if args.include_packed:
    series += [('amd64','packed-1','cold-r4'), ('amd64','packed-2','cold-r4')]
if args.include_bytecode:
    assert args.include_packed
    series += [('amd64','bytecode-1','cold-r5'), ('amd64','bytecode-2','cold-r5')]
rows = []
for arch, name, expected in series:
    run = qa['verify'](arch, name, out)
    assert run['image'] == expected
    trace = (out/arch/name/'desktop.serial.log').read_text(errors='replace')
    if arch == 'amd64' and expected != 'cold-r2':
        def stamp(marker):
            match = re.search(r'\[\s*([\d.]+)\][^\n]*: '+marker+r'\s*$', trace, re.M)
            if not match:
                raise ValueError(f'{name}: missing {marker}')
            return float(match[1])
        run['app_gate_lead_s'] = round(stamp('ZUNO_ANDROID_READY') - stamp('ZUNO_ANDROID_APP_SERVICES_READY'), 2)
    if expected=='cold-r5':
        final = json.loads((out/arch/name/'pass.json').read_text())
        assert 'com.farmerbb.notepad/' in final['foreground_after_boot_completed']
        assert json.loads((out/arch/name/'pass.json').read_text())['waydroid_loaded_shipped_bytecode']
    rows.append(run)
assert len({r['boot_id'] for r in rows}) == len(rows)
before = [r['verified_window_s'] for r in rows if r['image']=='cold-r2']
after = [r['verified_window_s'] for r in rows if r['arch']=='amd64' and r['image']=='cold-r3']
old,new = median(before),median(after)
selected = 'cold-r3'
pack_summary = []
if args.include_packed:
    compressed = out/'amd64/cold-r4/android.squashfs'
    legacy = qa['BUILD']/'android-systemui-after-rollback-r1/patched-r2/amd64/android.squashfs'
    log = (out/'repack-retry.log').read_text(errors='replace')
    assert 'BOTH_XATTR_TABLES_ABSENT' in log
    assert 'PIN_PAIR_AND_REFUSAL_PASSED' in log and 'ZUNO_COLD_PROFILE_VERIFIED' in log
    manifest = (compressed.parent/'artifacts.sha256').read_text().splitlines()
    assert qa['sha'](compressed)+'  android.squashfs' in manifest
    assert qa['sha'](compressed.with_name('root.squashfs'))+'  root.squashfs' in manifest
    compressed_median = median(r['verified_window_s'] for r in rows if r['image']=='cold-r4')
    if compressed_median < new:
        selected,new = 'cold-r4',compressed_median
    pack_summary = ['The second x86-64 variant used Zstandard level 6 and 64 KiB SquashFS blocks. Its median was '
                    f'{compressed_median:.2f} s. The readiness-only variant measured {median(after):.2f} s.',
                    f'Optional x86-64 runtime pack size: {legacy.stat().st_size:,} bytes before, '
                    f'{compressed.stat().st_size:,} bytes repacked. The builder compared decoded contents, mode, '
                    'ownership, file type, timestamps and extended attributes. The root accepts both authorized pack digests '
                    'and still verifies the entire pack before mounting. The isolated two-pin acceptance and same-size corruption refusal checks passed.']

if args.include_bytecode:
    packed = out/'amd64/cold-r5'
    log = (out/'bytecode-retry.log').read_text(errors='replace')
    count = int(re.search(r'PRECOMPILED_MODULES (\d+)',log)[1])
    assert 'PIN_PAIR_AND_REFUSAL_PASSED' in log and 'ZUNO_COLD_PROFILE_VERIFIED' in log
    assert 'BOTH_XATTR_TABLES_ABSENT' in log
    for line in (packed/'artifacts.sha256').read_text().splitlines():
        digest,filename=line.split()
        assert qa['sha'](packed/filename)==digest
    compiled_median = median(r['verified_window_s'] for r in rows if r['image']=='cold-r5')
    if compiled_median < new:
        selected,new = 'cold-r5',compiled_median
    legacy_size = (qa['BUILD']/'android-systemui-after-rollback-r1/patched-r2/amd64/android.squashfs').stat().st_size
    packed_size = (packed/'android.squashfs').stat().st_size
    pack_summary.append(f'The final x86-64 optional runtime saves {(legacy_size-packed_size)/(1024**2):.1f} MiB compared with the previous qualified pack. '
                        'ARM64 uses the existing ARM64 runtime pack with the shared desktop launcher.')
    pack_summary += [f'The bytecode variant measured {compiled_median:.2f} s. The build used its shipped x86-64 interpreter to precompile '
                     f'{count} existing Python modules imported by the Waydroid launch services. Both runs verified that the guest actually loaded '
                     f'the shipped app-manager bytecode. This optional pack is {(packed/"android.squashfs").stat().st_size:,} bytes.']
results = dict(selected_x86_candidate=selected, arm64_regression_candidate='cold-r3', previous_median_s=old,candidate_median_s=new,reduction_s=round(old-new,2),
               reduction_percent=round(100*(old-new)/old,2),runs=rows,physical_arm64='pending')
(out/'verified-results.json').write_text(json.dumps(results, indent=2)+'\n')
report = [
    'ZunoOS | Android cold startup on x86-64 QEMU','',
    f'Median desktop icon to verified window: {old:.2f} s before, {new:.2f} s after. '
    f'Observed change: {abs(old-new):.2f} s {"faster" if new < old else "slower"} ({100*abs(old-new)/old:.1f}%).',
    f'The selected x86-64 engineering candidate is {selected}. This small QEMU sample describes this host.',
    '', 'Architecture and run        Host seconds    Guest icon to tablet (s)    Tablet width × height (dp)',
]
for r in rows:
    dp=r['app_dp']
    report.append(f"{r['arch']} {r['label']:<17} {r['verified_window_s']:>9.2f} {r['tablet_launch_s']:>25.2f}    {dp['width']} × {dp['height']}")
report += [
    '', 'Change and scope', '',
    'On x86-64 QEMU the returning app can start once user 0 is unlocked and Package Manager, Window Manager and the Waydroid platform service are available. '
    'Only the registered app launch uses this earlier signal. Other runtime consumers still wait for the normal readiness marker. '
    'The app worker checks the installed APK digest and resolves its launcher activity before opening the window. '
    'The readiness-only build kept the original Android pack. Guest CPU/RAM allocation was held constant.',
    *pack_summary, '', 'Build verification', '',
    'The first compressed-pack check encountered a filesystem with no extended-attribute table. '
    'The build now reads both SquashFS superblocks and verifies that both lack that table. '
    'The bytecode build also normalizes new cache timestamps to the precision supported by SquashFS. '
    'The final readback checks passed. Rejected build attempts were excluded from the timed tests.',
    '', 'Measurement', '',
    'The controls used the previously verified cold-r2 image. Each run powered on a fresh private disk overlay from the same saved installation for its architecture. '
    'The benchmark checked for an inactive Android service and absent system_server before the icon gesture. '
    'The host timer includes the foreground activity, tablet configuration and visible scanout checks. The supplementary guest timer ends when the tablet resize completes.',
    'The timed x86-64 runs alternated revised, control, revised, control, with four vCPUs and 4096 MiB under TCG. '
    'The ARM64 regression used two vCPUs and 3072 MiB under HVF. Host disk caches were allowed to persist. An exploratory control that overlapped image preparation '
    'is excluded. The two-run medians describe this host and workload. The two compressed and two bytecode trials, when included, ran sequentially after the ARM64 check and their respective image builds.',
    '', 'Persistence and footprint', '',
]
for arch in ('amd64','arm64'):
    r=next(r for r in rows if r['arch']==arch and r['image']==(selected if arch=='amd64' else 'cold-r3'))
    delta=r['root_bytes']-(qa['OUT']/arch/'cold-r2/root.squashfs').stat().st_size
    report.append(f"{arch}: the saved note {r['note']} appeared in the note list and adjacent reading pane. "
                  f"The compressed root is {r['root_bytes']:,} bytes (delta {delta:+,}).")
report += ['Each run has a serial log, app UI XML, screenshots and a pass receipt. The APK and encrypted state identifiers were checked against the original installation. '
           'No System UI crash or unresponsive dialog was found in the recorded checks. Physical ARM64 testing is pending. The candidates are unsigned engineering images.']
(out/'Verification.txt').write_text('\n'.join(report)+'\n')
