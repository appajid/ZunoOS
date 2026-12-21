#!/usr/bin/env python3
"""Write the milestone report only from accepted dual-architecture evidence."""
import json,hashlib,shutil
from pathlib import Path
repo=Path(__file__).resolve().parents[1];ev=repo/'evidence/m10.2'
r=json.loads((ev/'verified-results.json').read_text())
assert r['status']=='M10.2 verified in QEMU; M10 remains open'
lines=['ZunoOS M10.2 — file search and folder navigation','Verified 14 November 2026','',
'Implemented: native current-folder filename search, Ctrl+F and pointer focus, visible clear control, a no-match view, UTF-8-safe Backspace, filtered-target name synchronization, and a clipped folder breadcrumb. Enter/Tab leaves search focus; another Enter opens the selected result. Escape in the search field clears the filter. File-action shortcuts are ignored while typing a query.',
'',
'Search is event-driven and adds no indexer, packages, services or polling timer. Queries are limited to 64 bytes, results to 512, directory scans to 4096 entries and open folder capabilities to 32 levels. ASCII letters match without case; other UTF-8 bytes match exactly. Filtering happens before the result cap, so a matching name beyond the first 512 unfiltered entries is reachable within the scan bound.',
'',
'Both architecture builds passed 28 existing filesystem/render checks and 28 search/navigation checks. Two QEMU boots per architecture passed real keyboard/pointer search and clear, no-match and input-action guards, file save/Trash/undo/rename and overwrite rejection, Settings maximize and Rust IPC, and note/wallpaper persistence. The second boot also created and searched a nested note, returned to the parent, and captured the folder breadcrumb.',
'',
'Independent read-only audits passed e2fsck, exact note/seed/nested-file bytes, empty Trash after undo, private modes/owner, 92 visible root entries, three native payload copies, unchanged package inventories and unchanged controls/Wi-Fi/keytrace helpers. Six settled RAM samples and four CPU intervals were collected per architecture. No failed systemd units were recorded.',
'',
'Resource observations (1 GiB RAM, 2 vCPUs, 1024x768, no NIC; images on USB-connected Macintosh HD2):']
for arch in ['amd64','arm64']:
 x=r['results'][arch]
 lines += ['',arch+':',f"Native executable: {x['native_bytes']:,} bytes; increase {x['native_growth_bytes']:,} bytes.",f"Idle MemTotal minus MemAvailable median: {x['idle_ram_median_mib']:.2f} MiB; range {min(x['idle_ram_mib_samples']):.2f}–{max(x['idle_ram_mib_samples']):.2f} MiB.",f"Median RAM change from rebuilt HD2 reference: {x['idle_ram_delta_median_mib']:+.2f} MiB.",f"Idle aggregate guest CPU range: {min(x['idle_cpu_busy_percent']):.2f}–{max(x['idle_cpu_busy_percent']):.2f}%.",f"Native scan maximum in the 90-entry first-boot fixture: {x['search_scan_max_us']/1000:.3f} ms (excludes deliberate QMP key pacing and display latency).",f"First-frame guest monotonic timestamps: {x['first_frame_monotonic_s']} seconds.",f"Recorded GUI conditions across two boots: {x['gui_checks']}."]
lines += ['',
'All fixed regression gates passed: native growth <=16 KiB, median idle RAM growth <=32 MiB versus the rebuilt HD2 reference, sampled idle guest CPU <=3%, and native 90-entry filter scans <=500 ms. These are prototype regression gates. ARM64 used HVF and x86-64 used TCG; timings are not physical benchmarks or controlled comparisons with prior internal-SSD runs. RAM is the kernel total-minus-available measure, not process RSS. The seeded fixture differs from the reference personal folder.',
'',
'Issues corrected: filtered selection left an old name in the name field; a narrower search retained a prior result-cap warning. Delete could enter an ASCII control byte into a query; it is now rejected. Dedicated regression checks cover all three. A test-only misleading-indentation warning was fixed under -Werror. Rejected candidates, interrupted pilot logs and backing chains are retained separately and excluded from acceptance.',
'',
'M10.2 is verified in QEMU; M10 remains open. Physical ARM64 remains pending. The physical ThinkPad USB is unchanged. These are disposable diagnostic-derived development profiles, separate from the signed M9 A/B fixtures. Secure compositor-enforced lock, application notifications, recent files, broader input/accessibility/scaling and signed-slot desktop integration remain separate gates. Search is not recursive or locale-aware. Windows application workflows were not re-certified in this increment.',
'',
'Final image folders on Macintosh HD2:', '/Volumes/Macintosh HD2/ZunoOS/build/m10.2-release-amd64','/Volumes/Macintosh HD2/ZunoOS/build/m10.2-release-arm64',
'',
'Each image folder contains checksums, the accepted results index and source fingerprints. Test overlays/audit images retain the verification state; the primary raw file has the fresh 90-note test fixture. Source and text/screenshot evidence remain in the source workspace. No private signing key is included.',
'',
'Reproduction: start the retained storage builder; use fresh output folders cloned from desktop-diag7-rebuilt-20261114-{ARCH}, then run build-m102-native.sh and patch-m102-image.sh for each architecture. Patch uses a test-only personal-directory reset and must only target these fresh regular-file clones. On the Mac run scripts/test_m102.py ARCH. Convert each stopped workflow overlay into its profile audit.img; in Linux run scripts/audit-m102-state.sh ARCH. scripts/summarize_m102.py requires both unit suites, both GUI results, both independent audits, fingerprints and resource gates before acceptance.',
'',
'Raw evidence: outputs/zunoos/evidence/m10.2/verified-results.json and adjacent build, serial, screenshot and storage audit records.']
report=repo.parent/'ZunoOS_M10_2_Verified_Results_2026-11-14.txt';report.write_text('\n'.join(lines)+'\n')
external=Path('/Volumes/Macintosh HD2/ZunoOS/m10.2');external.mkdir(exist_ok=True)
shutil.copyfile(report,external/report.name);shutil.copyfile(ev/'verified-results.json',external/'verified-results.json')
for arch in ['amd64','arm64']:
 folder=repo/f'build/m10.2-release-{arch}';shutil.copyfile(ev/'verified-results.json',folder/'M10.2-VERIFIED.json');shutil.copyfile(ev/'source-inputs.json',folder/'source-inputs.json')
 (folder/'README.txt').write_text('ZunoOS M10.2 QEMU development fixture. 90 seeded test notes.\nPrimary file: '+('rootfs.ext4' if arch=='arm64' else 'zunoos-m8-thinkpad-bios.img')+'\nSee M10.2-VERIFIED.json and the external m10.2 report for scope.\nKeep the primary image and retained QCOW backing chains together.\nPhysical ARM64 testing remains pending.\n')
 hashes={}
 for name in ['image.sha256','M10.2-VERIFIED.json','source-inputs.json','parent-REBUILD-SHA256SUMS','README.txt','vmlinuz','initrd.img','evidence.vfat']:
  p=folder/name
  if p.is_file():hashes[name]=hashlib.sha256(p.read_bytes()).hexdigest()
 # Primary image was fully hashed in Linux after patching; QEMU writes used separate overlays.
 primary='rootfs.ext4' if arch=='arm64' else 'zunoos-m8-thinkpad-bios.img'
 hashes[primary]=(folder/'image.sha256').read_text().split()[0]
 (folder/'SHA256SUMS').write_text(''.join(f'{h}  {n}\n' for n,h in sorted(hashes.items())))
 for name in hashes:(folder/name).chmod(0o444)
 (folder/'SHA256SUMS').chmod(0o444)
print(report)
