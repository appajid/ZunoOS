"""Audit four-vCPU cold launches with two authenticated Android media layouts."""
import json
from pathlib import Path
import re
import runpy
from statistics import median
import struct
import xml.etree.ElementTree as ET

prior = runpy.run_path(str(Path(__file__).with_name('report-android-startup-services.py')))
build = prior['build']
out = build/'android-cold-launch-r10'
old = build/'android-cold-launch-r9'
old_media = build/'android-cold-launch-r8/amd64/cold-r17'
new_media = out/'amd64/cold-r19'
checked = prior['checked_run']
audit = prior['audit']
checked.__globals__['out'] = out
audit.__globals__['out'] = out
sha = prior['sha']


def block_size(folder):
    with (folder/'android.squashfs').open('rb') as source:
        magic, _, _, size, _, compressor = struct.unpack('<5IH', source.read(22))
    assert magic == 0x73717368 and compressor == 5
    return size


def x86(label, revision, folder, *, narrow=False, cache=None):
    cpu = 'max,la57=off,erms=off,fsrm=off'
    if narrow:
        cpu += ',avx=off,avx2=off,fma=off,f16c=off,vaes=off'
    row = checked(label, revision, True, cache, cpu)
    row['cpu_model'] = cpu
    row['tcg_cache_mib_requested'] = cache
    path = out/'amd64'/label
    receipt = json.loads((path/'pass.json').read_bytes())
    assert receipt['android_inactive_before_click']
    table, device = (path/'active-verity-table.txt').read_text().splitlines()
    fields = table.split()
    desc = (folder/'verity-format.txt').read_text()
    assert fields[4:6] == [device, device]
    assert fields[11] == re.search(r'^Root hash:\s+([a-f0-9]{64})$', desc, re.M)[1]
    assert fields[8] == re.search(r'^Data blocks:\s+(\d+)$', desc, re.M)[1]
    row['media_reads'] = receipt['android_media_reads']
    assert all(row['media_reads'][k] > 0 for k in ('rd_bytes', 'rd_operations'))
    if narrow:
        flags = set((path/'cpu-flags.txt').read_text().split())
        assert {'sse4_2','aes','sha_ni'} <= flags
        assert not flags.intersection({'avx','avx2','fma','f16c','vaes'})
    def flushes(stamp):
        return int(re.search(r'TB flush count\s+(\d+)', (path/f'tcg-{stamp}.txt').read_text())[1])
    row['tcg_flushes_during_launch'] = flushes('at-window') - flushes('before-icon')
    trace = (path/'desktop.serial.log').read_text(errors='replace')
    assert re.search(r': ZUNO_ANDROID_UNLOCK_VERIFIED event=[01]\s*$', trace, re.M)
    assert 'Kernel panic - not syncing' not in trace
    memory = (path/'guest-memory.txt').read_text()
    row['guest_memavailable_after_open_kib'] = int(re.search(r'^MemAvailable:\s+(\d+)',memory,re.M)[1])
    return row


def main():
    previous = [prior['tools']['verify']('amd64', f'event-{i}', old) for i in (1, 2, 3)]
    target = median(r['verified_window_s'] for r in previous)
    assert target == 84.86
    ctrl = [x86(f'control-{i}','cold-r18',old_media) for i in (1, 2)]
    blocks = [x86(f'blocks-{i}','cold-r19',new_media) for i in (1, 2, 3)]
    groups = {'16 KiB blocks': blocks}
    for prefix, title, narrow, cache in [('simd','128-bit vectors',True,None), ('jit','2 GiB translation cache',False,2048)]:
        trials = []
        for i in (1, 2, 3):
            label = f'{prefix}-{i}'
            if (out/'amd64'/label/'pass.json').is_file():
                trials.append(x86(label,'cold-r18',old_media,narrow=narrow,cache=cache))
        if trials:
            groups[title] = trials
    rejected = out/'amd64/lazy-1'
    problem = ET.parse(rejected/'reopened-list-failed.xml')
    assert any(n.get('package')=='android' and n.get('text')=='Seedvault keeps stopping' for n in problem.iter('node'))
    assert 'ZUNO_ANDROID_LAZY_PRIMARY_CONFIG' in (rejected/'desktop.serial.log').read_text(errors='replace')
    assert 'Missing UI element Zuno-amd64-5d588675' in (out/'lazy-1.log').read_text()
    assert not (rejected/'pass.json').exists()
    selected, candidate = min(((name, samples) for name, samples in groups.items() if len(samples)==3),
                              key=lambda group: median(r['verified_window_s'] for r in group[1]))
    arm = audit('arm64', 'tablet-1')
    confirmation = x86('confirmation','cold-r18',old_media,cache=2048)
    assert selected == '2 GiB translation cache'
    for run in [*candidate,confirmation]:
        events = (out/'amd64'/run['label']/'framework-events.txt').read_text()
        assert 'boot_progress_system_run' in events
        assert not re.search(r'(?:am_crash|am_anr).*?(?:notepad|seedvault|systemui)', events, re.I)
    rows = ctrl + [row for samples in groups.values() for row in samples] + [confirmation,arm]
    assert len({r['boot_id'] for r in rows + previous}) == len(rows) + len(previous)
    assert block_size(old_media) == 65536 and block_size(new_media) == 16384
    assert sha(old_media/'android.squashfs') == json.loads((old/'verified-results.json').read_bytes())['pack_sha256']
    manifest = dict(line.split()[::-1] for line in (new_media/'artifacts.sha256').read_text().splitlines())
    for name in ('android.squashfs', 'root.squashfs'):
        assert manifest[name] == sha(new_media/name)
    assert manifest['root.squashfs'] == blocks[0]['root_sha256']
    builder = (out/'blocks-build.serial.log').read_text(errors='replace')
    assert 'ALPHA_BUILD_STATUS_0' in builder and 'ZUNO_QEMU_VERIFIED_MEDIA_BUILT' in builder
    times = [r['verified_window_s'] for r in candidate]
    current = median(times)
    control = median(r['verified_window_s'] for r in ctrl)
    count = sum(t < target for t in times)
    pack = new_media if candidate is blocks else old_media
    size = (pack/'android.squashfs').stat().st_size
    extra = size - (old_media/'android.squashfs').stat().st_size
    delta = candidate[0]['root_bytes'] - ctrl[0]['root_bytes']
    if candidate[0]['image'] == 'cold-r18':
        assert candidate[0]['root_sha256'] == ctrl[0]['root_sha256']
    all_four = [*times, confirmation['verified_window_s']]
    all_median = median(all_four)
    result = dict(confirmation_seconds=all_four[-1], all_four_median_seconds=all_median,
                  all_four_trials_under_target=sum(t < target for t in all_four),
                  rejected_runtime={'image':'cold-r20','trial':'lazy-1','failure':'Seedvault crash dialog obscured Notepad','promoted':False},
                  selected_image=candidate[0]['image'], selected_profile=selected, candidate_seconds=times,
                  candidate_median_seconds=current, historical_median_seconds=target,
                  historical_seconds=[r['verified_window_s'] for r in previous],
                  fresh_control_median_seconds=control, trials_under_target=count,
                  improvement_vs_historical_seconds=round(target-current,2), improvement_vs_control_seconds=round(control-current,3),
                  root_sha256=candidate[0]['root_sha256'], pack_sha256=sha(pack/'android.squashfs'), root_size_delta_bytes=delta,
                  pack_bytes=size, pack_delta_bytes=extra, trials={k:[r['label'] for r in rs] for k,rs in groups.items()},
                  runs=rows, physical_arm64='pending', signed=False)
    lines = ['ZunoOS Android cold startup and tablet note persistence', '',
             f'{selected}. x86-64 median {current:.2f} s. Previous median {target:.2f} s. Fresh control median {control:.3f} s.',
             f'{count} of three selected boots finished below {target:.2f} s.',
             f'Independent confirmation {all_four[-1]:.2f} s. Across all four boots the median was {all_median:.3f} s and {sum(t<target for t in all_four)} of four were below the target.',
             '', 'Guest | Trial | Root | Seconds from desktop icon click to verified window | Tablet size (dp) | Media read (MiB) | Read requests | Host QEMU RSS at window (MiB)']
    for r in rows:
        g = r['app_dp']
        rd = r.get('media_reads',{})
        metrics = f"{rd['rd_bytes']/1048576:.1f} | {rd['rd_operations']:,} | {r['host_qemu_rss_at_window_kib']/1024:.1f}" if rd else '— | — | —'
        lines.append(f"{r['arch']} | {r['label']} | {r['image']} | {r['verified_window_s']:.2f} | {g['width']} × {g['height']} | {metrics}")
    lines += ['', 'Experiments']
    for name, samples in groups.items():
        values = [r['verified_window_s'] for r in samples]
        summary = f'median {median(values):.2f} s' if len(values) == 3 else 'exploratory run only'
        lines.append(f"{name} — {', '.join(f'{t:.2f}' for t in values)} s ({summary}).")
    lines += ['', 'The optional x86-64 Android pack was rebuilt with 16 KiB LZ4 SquashFS blocks. The control uses 64 KiB blocks. The builder compared decoded files and metadata, generated a fresh dm-verity tree and embedded its verified pin in the new root.',
              f"16 KiB pack growth {(new_media/'android.squashfs').stat().st_size-(old_media/'android.squashfs').stat().st_size:,} bytes versus the previous 64 KiB pack."]
    lines.append('An additional default-cache prototype used lazy class preloading in the primary Android zygote. During that boot a “Seedvault keeps stopping” system dialog covered Notepad. Note recovery failed, so no duration from that boot was admitted. The prototype hook was removed from the ordinary startup source. Its code, failure screenshot, UI hierarchy and log are retained under amd64/cold-r20/rejected-source and amd64/lazy-1. The selected profile uses stock zygote startup and reopened the note in a separate confirmation boot.')
    if '128-bit vectors' in groups:
        lines.append('The 128-bit profile disables AVX, AVX2, FMA, F16C and VAES in the x86 emulator. The audit checked the live guest CPU flags, including AES, SHA-NI and SSE4.2. Other applications that require AVX need the ordinary CPU profile.')
    if '2 GiB translation cache' in groups:
        lines.append('The larger translation-cache profile gives the host QEMU process a 2048 MiB code cache. The default is approximately 1024 MiB. This consumes host resources separately from the 4096 MiB guest. Capacity, translation flushes and host RSS are captured in the measurements.')
    lines += [f"Selected pack {size:,} bytes ({extra/1048576:+.2f} MiB). Compressed OS root {candidate[0]['root_bytes']:,} bytes ({delta:+,} bytes versus control).",
              '', 'Method',
              'Each x86-64 trial cold-booted a distinct Q35 TCG VM with four vCPUs and 4096 MiB. All used independent overlays on the same powered-off encrypted installation and the same six prepared ART packages. Android was stopped before the launcher gesture. No guest memory snapshot was restored. VMs ran sequentially and host filesystem caches could persist.',
              'The host timer includes verification of the foreground Notepad activity, landscape geometry and visible Wayland window. The saved-note check follows that interval. The audit matched the active media device and verity root hash, damaged-block refusal, clean runtime teardown, guest serial hashes and screenshots.',
              '', 'Original note',
              f"Notepad 3.0.6 reopened {candidate[0]['note']} on x86-64 and {arm['note']} on ARM64. Both notes appeared in the list and adjacent editor. The APK digest and encrypted state UUID matched the original installations.",
              'ARM64 used its existing cold-r3 image on two vCPUs with 3072 MiB in QEMU HVF. Physical ARM64 remains pending. These are unsigned engineering results.',
              '', 'Reproduction']
    r = candidate[0]
    options = (' --narrow-x86-vectors' if selected=='128-bit vectors' else '') + (f" --tcg-cache-mib {r['tcg_cache_mib_requested']}" if r['tcg_cache_mib_requested'] else '')
    lines += [f"python3 scripts/test-guided-apk.py amd64 NEW_LABEL reboot --benchmark --series 10 --parent pad-4 --candidate {r['image']} --vcpus 4 --compact-x86-cpu --prepared-state{options}",
              'python3 scripts/test-guided-apk.py arm64 NEW_LABEL reboot --benchmark --series 10 --parent pad-4 --candidate cold-r3']
    for name, content in [('Verification.txt','\n'.join(lines)), ('verified-results.json',json.dumps(result,indent=2))]:
        path = out/name
        path.write_text(content+'\n')
        assert path.read_text() == content+'\n'
    print('\n'.join(lines[:5]))


if __name__ == '__main__':
    main()
