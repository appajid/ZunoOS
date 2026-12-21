#!/usr/bin/env python3
"""Publish a report only after the dual-architecture M10.3 acceptance gate."""
from pathlib import Path
import json,hashlib,shutil
repo=Path(__file__).resolve().parents[1];ev=repo/'evidence/m10.3'
r=json.loads((ev/'verified-results.json').read_text());assert r['status']=='M10.3 verified in QEMU; M10 remains open'
lines=['ZunoOS M10.3 — desktop appearance and preferences','Verified 14 November 2026','',
'M10.3 adds desktop light/dark palettes and a native Appearance panel. F7 or the header entry opens it; L/D and pointer buttons choose a color scheme. Calm/Purple wallpaper choices are separate, F6 remains available, and System Settings opens the existing application and Rust-backed settings path.',
'',
'The theme applies to the desktop shell, Files, search, Activity and desktop control pages. Applications, including the separate System Settings window, keep their own presentation. No package, service, indexer, animation timer or background watcher was added.',
'',
'Color scheme and wallpaper are saved as separate private single-byte files at the personal-directory capability, including when the user is browsing a nested folder. Reads are bounded, nonblocking and refuse symlinks/nonregular files. Saves use a private exclusive temporary file, fsync, atomic rename and directory fsync. Malformed regular preferences fall back to defaults and can recover through a valid save; special-file destinations are rejected. A rejected save keeps the active choice. Successful writes leave no temporary files. These checks establish clean-reboot persistence, not arbitrary power-loss certification.',
'',
'Each architecture passed 28 original Files/render checks, 28 search/navigation checks and 37 appearance/preference checks: 93 native checks per architecture. The new checks include both input methods, reload, nested-root routing, ownership/modes, symlink/FIFO/directory rejection, hardlink isolation, malformed values, bounded temporary-name collisions, descriptor stability and both rendered palettes.',
'',
'Each architecture also passed an actual two-boot QEMU desktop workflow: existing search, Files, Trash/undo/rename and overwrite denial; Settings maximize and Rust IPC; appearance keyboard/pointer controls, independent wallpaper choices, opening System Settings from Appearance, and color/wallpaper/note persistence after reboot. Screenshots were inspected for light/dark presentation and persisted choices.',
'',
'Independent read-only disk audits checked ext4, saved note/nested-file bytes, empty Trash, private ownership/modes, exact preference bytes, no temporary preference files, 92 visible root entries, unchanged packages/helpers and all three native payload copies. Before/after manifests also confirmed that patching each fresh image left the entire existing personal directory unchanged.',
'',
'Resource observations: 1 GiB RAM, two vCPUs, 1024x768, no NIC; bulk images and test data on USB-connected Macintosh HD2. ARM64 uses HVF; x86-64 uses TCG.']
for arch in ['amd64','arm64']:
 x=r['results'][arch];lines+=['',arch+':',f"Native executable: {x['native_bytes']:,} bytes; change from M10.2: {x['native_growth_bytes']:+,} bytes.",f"Idle total-minus-available RAM median: {x['idle_ram_median_mib']:.2f} MiB; range {min(x['idle_ram_mib_samples']):.2f}–{max(x['idle_ram_mib_samples']):.2f} MiB.",f"Median RAM change from M10.2: {x['idle_ram_delta_median_mib']:+.2f} MiB.",f"Sampled idle aggregate guest CPU: {min(x['idle_cpu_busy_percent']):.2f}–{max(x['idle_cpu_busy_percent']):.2f}%.",f"Maximum native search scan in the first-boot 90-entry fixture: {x['search_scan_max_us']/1000:.3f} ms.",f"Guest first-frame monotonic timestamps: {x['first_frame_monotonic_s']} seconds.",f"Recorded QEMU conditions: {x['gui_checks']} across two boots."]
lines+=['',
'All predeclared resource gates passed: native executable growth <=16 KiB over M10.2, median idle RAM growth <=32 MiB, idle guest CPU <=3%, and native 90-entry search scans <=500 ms. File size can absorb code changes into existing ELF alignment padding; unchanged file size does not mean zero code or runtime cost. RAM is kernel MemTotal minus MemAvailable, not process RSS. Search timing excludes intentional QMP key pacing and display latency. Boot timings are observations on USB-connected HD2, not controlled physical/SSD comparisons.',
'',
'An initial test assumed /proc was mounted inside the minimal compiler SDK. The descriptor-count test was corrected to use direct descriptor inspection; both complete suites were then rerun. The first QEMU pilot sent F7 before keyboard focus returned from Settings; the runner now waits for the actual launcher focus event instead of a fixed delay. Rejected test and QEMU pilot logs remain separate from accepted results. Atomic preference I/O also replaces the previous in-place wallpaper write and blocking/symlink-following wallpaper read.',
'',
'M10.3 is verified in QEMU; M10 remains open for its other desktop gates. Physical ARM64 remains pending. The physical ThinkPad USB is unchanged. Secure compositor-enforced lock, external application notifications, recent files, wider input/accessibility/scaling and signed M9 desktop integration remain separate increments. Windows workflows were not re-certified here.',
'',
'Final retained HD2 profiles:', '/Volumes/Macintosh HD2/ZunoOS/build/m10.3-release-amd64','/Volumes/Macintosh HD2/ZunoOS/build/m10.3-release-arm64',
'',
'These are diagnostic-derived development profiles with the preserved synthetic 90-note fixture, separate from personal installations and signed M9 slots. Primary raw images are read-only; QEMU writes went into separate retained overlays. Master manifests, source fingerprints and accepted results are beside each image. No private signing key is included.',
'',
'Reproduction: make fresh regular-file clones of the M10.2 masters on HD2, with the fresh-clone sentinel required by patch-m103-image.sh. In the retained storage builder run build-m103-native.sh ARCH, verify SDK/source copies, then patch-m103-image.sh ARCH. The patcher refuses to repeat after successful patching and preserves the personal directory. On the Mac run test_m103.py ARCH. After each runner stops, convert its retained workflow overlay to its profile audit.img. In Linux run audit-m103-state.sh ARCH. summarize_m103.py requires both native suites, both GUI records, independent storage audits, fingerprints and resource gates before acceptance.',
'',
'Raw evidence: outputs/zunoos/evidence/m10.3/verified-results.json and adjacent build, serial, screenshot and audit records.']
report=repo.parent/'ZunoOS_M10_3_Verified_Results_2026-11-14.txt';report.write_text('\n'.join(lines)+'\n')
external=Path('/Volumes/Macintosh HD2/ZunoOS/m10.3');external.mkdir(exist_ok=True);shutil.copyfile(report,external/report.name);shutil.copyfile(ev/'verified-results.json',external/'verified-results.json')
for arch in ['arm64','amd64']:
 d=repo/f'build/m10.3-release-{arch}';shutil.copyfile(ev/'verified-results.json',d/'M10.3-VERIFIED.json');shutil.copyfile(ev/'source-inputs.json',d/'source-inputs.json')
 (d/'README.txt').write_text('ZunoOS M10.3 QEMU development fixture. Desktop appearance/preferences.\n90 existing synthetic notes preserved. No personal-directory reset.\nSee M10.3-VERIFIED.json for scope. Physical ARM64 remains pending.\nRetain master images and their QCOW backing chains.\n')
 hashes={}
 for name in ['image.sha256','M10.3-VERIFIED.json','source-inputs.json','README.txt','parent-SHA256SUMS','user-tree-before-patch.json','user-tree-after-patch.json','vmlinuz','initrd.img','evidence.vfat']:
  p=d/name
  if p.is_file():hashes[name]=hashlib.sha256(p.read_bytes()).hexdigest()
 hashes['rootfs.ext4' if arch=='arm64' else 'zunoos-m8-thinkpad-bios.img']=(d/'image.sha256').read_text().split()[0]
 (d/'SHA256SUMS').write_text(''.join(f'{h}  {n}\n' for n,h in sorted(hashes.items())))
 for name in hashes:(d/name).chmod(0o444)
 (d/'SHA256SUMS').chmod(0o444)
print(report)
