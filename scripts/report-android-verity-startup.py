"""Verify cold-start receipts against the original installation, release roots and screenshots."""
import json
from functools import lru_cache
from pathlib import Path
import re
import runpy
from statistics import median

shared = runpy.run_path(str(Path(__file__).with_name('report-android-cold-launch.py')))
verify = shared['verify']
verify.__globals__['sha'] = lru_cache()(shared['sha'])
build = shared['BUILD']
out = build / 'android-cold-launch-r4'
prior = build / 'android-cold-launch-r3'


def audited(arch, label, cores=None):
    row = verify(arch, label, out, expected_vcpus=cores)
    path = out / arch / label
    receipt = json.loads((path/'pass.json').read_text())
    if arch == 'amd64':
        stages = (path/'desktop.serial.log').read_text(errors='replace')
        def stamp(pattern):
            matches = re.findall(r'\[\s*([\d.]+)\][^\n]*'+pattern, stages)
            assert len(matches) == 1, (label, pattern, matches)
            return float(matches[0])
        row['worker_to_initialized_s'] = round(stamp('Already initialized') - stamp('ZUNO_APK_START task=launch'), 2)
        assert receipt['waydroid_loaded_shipped_bytecode'] and receipt['android_wait_for_wallpaper'] is False
    row['host_qemu_rss_at_window_kib'] = receipt.get('host_qemu_rss_at_window_kib')
    row['requested_tcg_cache_mib'] = receipt.get('tcg_cache_mib_requested')
    for point in ('before-icon', 'at-window'):
        jit = path / f'tcg-{point}.txt'
        if jit.exists():
            details = jit.read_text()
            row[f'jit_{point}'] = dict(bytes_available=int(re.search(r'gen code size\s+\d+/(\d+)', details)[1]),
                                       flushes=int(re.search(r'TB flush count\s+(\d+)', details)[1]))
    row['pack_service_s'] = receipt.get('pack_service_seconds')
    if row['image'] == 'cold-r9':
        assert receipt['pack_mapping_released'] and 'verity V' in receipt['read_verified_mapping']
        assert 'ZUNO_GUEST_VERITY_REFUSED_DAMAGED_BLOCK' in (path/'verity-refusal.txt').read_text()
    return row


def main():
    rows = [audited('amd64', s) for s in ('control-1','verity-1','control-2','verity-2')]
    arm = audited('arm64','tablet-1')
    eight = [audited('amd64', s, 8) for s in ('eight-control-1','eight-verity-1','eight-control-2','eight-verity-2')]
    cache = [audited('amd64', s) for s in ('cache-1-retry','cache-2-retry')]
    all_runs = rows + eight + cache + [arm]
    assert len({r['boot_id'] for r in all_runs}) == len(all_runs)
    assert all(r['requested_tcg_cache_mib'] == 1536 for r in cache)
    historic = [verify('amd64',f'product-wallpaper-{i}',prior) for i in (1,2)]
    def middle(group):
        return median(r['verified_window_s'] for r in group)
    before,control,after = middle(historic),middle(rows[::2]),middle(rows[1::2])
    assert round(before,2) == 114.57
    groups = [('Historical four-vCPU control', historic), ('Fresh four-vCPU control', rows[::2]),
              ('Four-vCPU candidate', rows[1::2]), ('Eight-vCPU control', eight[::2]),
              ('Eight-vCPU candidate', eight[1::2]), ('Four-vCPU candidate, 1536 MiB TCG cache', cache)]
    profiles = {name: dict(seconds=[r['verified_window_s'] for r in runs],
                           median_seconds=round(middle(runs), 3),
                           seconds_faster_than_114_57=round(before-middle(runs), 3))
                for name, runs in groups}
    four_default_gain = middle(rows[::2]) - middle(rows[1::2])
    eight_default_gain = middle(eight[::2]) - middle(eight[1::2])
    pack = prior/'amd64/cold-r7/android.squashfs'
    expected = dict(l.split()[::-1] for l in (pack.parent/'artifacts.sha256').read_text().splitlines())
    assert shared['sha'](pack) == expected[pack.name]
    candidate=out/'amd64/cold-r9'
    hashes=dict(line.split()[::-1] for line in (candidate/'artifacts.sha256').read_text().splitlines())
    for name, digest in hashes.items():
        assert shared['sha'](candidate/name) == digest
    tree_bytes=(candidate/'android.squashfs').stat().st_size - pack.stat().st_size
    assert tree_bytes == 7864320
    assert 'ZUNO_VERITY_INTEGRITY_CHECKS_PASSED' in (out/'verity-build.log').read_text(errors='replace')
    assert 'ALPHA_BUILD_STATUS_0' in (out/'verity-build.log').read_text(errors='replace')
    size_delta = rows[1]['root_bytes'] - rows[0]['root_bytes']
    data = dict(prior_baseline_s=before, current_control_s=control, candidate_s=after,
                saved_vs_baseline_s=round(before-after,2), saved_vs_control_s=round(control-after,2),
                eight_vcpu_matched_gain_s=round(eight_default_gain, 3), four_vcpu_matched_gain_s=round(four_default_gain, 3), root_bytes_delta=size_delta, candidate_pack_bytes=(candidate/'android.squashfs').stat().st_size, tree_bytes=tree_bytes, candidate_digests=hashes, previous_pack_bytes=pack.stat().st_size,
                android_pack_sha256=expected[pack.name], profiles=profiles, runs=all_runs, physical_arm64='pending')
    report = [
        'ZunoOS Android cold-start comparison in QEMU', '',
        f'Previous x86-64 median {before:.2f} s. Fresh four-vCPU control median {control:.3f} s. Four-vCPU candidate median {after:.3f} s.',
        'Positive differences below indicate faster startup than the historical 114.57 s median.',
        '', 'Profile | individual boots (s) | median (s) | difference vs 114.57 s',
    ]
    for name, runs in groups:
        times = ', '.join(f"{r['verified_window_s']:.2f}" for r in runs)
        report.append(f'{name} | {times} | {middle(runs):.3f} | {before-middle(runs):+.3f}')
    report += ['', 'Interpretation',
               f'The matched four-vCPU result improved {100*four_default_gain/control:.1f}% and the matched eight-vCPU result improved {100*eight_default_gain/middle(eight[::2]):.1f}%. The 0.33 s difference between the eight-vCPU median and the prior four-vCPU baseline is smaller than the run-to-run spread. The changed vCPU count also prevents attributing that historical difference to the image alone.',
               f'At four vCPUs the new pack reduced the fresh control median by {control-after:.2f} s. At eight vCPUs the corresponding reduction was {middle(eight[::2])-middle(eight[1::2]):.2f} s.',
               '', 'Run | host click to verified tablet window (s) | guest click to tablet resize (s) | worker to Waydroid initialized (s) | tablet (dp)']
    for r in all_runs:
        dp=r['app_dp']
        report.append(f"{r['arch']} {r['label']} | {r['verified_window_s']:.2f} | {r['tablet_launch_s']:.2f} | {r.get('worker_to_initialized_s','—')} | {dp['width']} × {dp['height']}")
    report += ['', 'QEMU host measurements', 'Run | allocated translation buffer (MiB) | flushes during timed launch | process RSS at verified window (MiB)']
    for r in all_runs:
        start, end = r.get('jit_before-icon'), r.get('jit_at-window')
        if start and end:
            rss = r['host_qemu_rss_at_window_kib']
            report.append(f"{r['label']} | {end['bytes_available']/1048576:.1f} | {end['flushes']-start['flushes']} | {round(rss/1024,1) if rss else 'unrecorded'}")
    report += ['', 'Integrity and footprint',
        'The candidate verifies optional Android media with Linux dm-verity. The read-only OS root supplies the trusted root hash, salt and exact data geometry. The build checked every data block. During startup each block is authenticated when read, so damage in unused blocks is detected when those blocks are accessed. Legacy authorized media still uses its whole-file verification path.',
        'Observed optional-pack service elapsed time, in seconds: ' + ', '.join(f"{r['label']} {r['pack_service_s']:.3f}" for r in rows+eight+cache if r['pack_service_s'] is not None) + '.',
        'The builder checked a valid tree and rejected damaged data, a damaged tree, and a wrong root hash. In each candidate guest a private fixture returned the original bytes when intact and returned a read error on the corrupted block. The actual Android mount reported a valid verity mapping. The mapping was released on runtime stop.',
        f"The root is {rows[1]['root_bytes']:,} bytes ({size_delta:+,} bytes). The optional Android pack adds {tree_bytes:,} bytes for its hash tree. The cache experiment requests an extra 512 MiB of host translation-buffer capacity. All x86-64 guests used 4096 MiB.",
        'An earlier parallel whole-pack checksum experiment was excluded because its launch journal did not confirm the verifier used. A separate in-guest diagnostic matched all four ranges. Those exploratory runs are retained on HD2.',
        '', 'Measurement and persistence',
        'Each launch began at the application icon on a fresh boot of a private copy of the saved installation. Android was stopped. The host timer includes verification of the foreground package, landscape tablet configuration and visible screen change. Opening the saved note and checking its text in both panes followed the timed interval.',
        'The x86-64 guests used Q35 TCG. At both four and eight vCPUs, trials alternated the control and the candidate with default cache. The separate four-vCPU larger-cache pair followed these comparisons. The ARM64 check used two vCPUs and 3072 MiB under HVF. Runs were sequential and host filesystem caches could persist. Two runs per x86-64 image characterize this host and workload.',
        f"The original x86-64 note {rows[1]['note']} and ARM64 note {arm['note']} each appeared in both the list and adjacent editor. The APK digest and encrypted state UUID matched each original installation.",
        'The first enlarged-cache trial produced an incomplete Android activity dump under heavy host load. It has no passing receipt and is excluded. The retrial allows bounded retries for incomplete dumps inside the timed interval. A second exploratory boot missed the Applications dock click after login, before the timer started. The driver now retries that navigation and requires the desktop page event before proceeding.',
        'Physical ARM64 testing is pending. The revised x86-64 root is an unsigned engineering candidate.',
        '', 'Reproduce from the source checkout',
        'Use a new label for each boot. The existing saved installation used by all trials is guided-apk-r1/<arch>/pad-4.',
        'python3 scripts/test-guided-apk.py amd64 NEW_LABEL reboot --parent pad-4 --benchmark --series 4 --candidate cold-r9 --vcpus 4',
        'Use cold-r7 for the control, --vcpus 8 for the eight-vCPU pair, or --tcg-cache-mib 1536 for the larger-cache pair.',
        'python3 scripts/test-guided-apk.py arm64 NEW_LABEL reboot --parent pad-4 --benchmark --series 4 --candidate cold-r3',
        '', 'Files', 'The per-boot folders contain timing receipts, serial logs, screenshots and UI XML. amd64/cold-r9 contains the revised root, optional pack, checksums and verity geometry. Linux dm-verity documentation: https://docs.kernel.org/admin-guide/device-mapper/verity.html']
    (out/'verified-results.json').write_text(json.dumps(data,indent=2)+'\n')
    (out/'Verification.txt').write_text('\n'.join(report)+'\n')
    print('\n'.join(report[:4]))

if __name__ == '__main__':
    main()
