#!/usr/bin/env python3
"""Publish M10.4 artifacts from accepted dual-architecture evidence."""
from pathlib import Path
import json,hashlib,shutil
repo=Path(__file__).resolve().parents[1];ev=repo/'evidence/m10.4'
r=json.loads((ev/'verified-results.json').read_text());assert r['status']=='M10.4 verified in QEMU; M10 remains open'
lines=['ZunoOS M10.4 — recently opened files','Verified 14 November 2026','',
'M10.4 adds a native Recent view, reached with F9, the header or Home. It retains at most eight recently opened personal-file paths, newest first, and opens read-only text previews. Keyboard selection and pointer controls are supported. Reopening never changes the current Files folder, filename, query or unsaved draft. Clear recent list keeps documents and clears the Recent preview.',
'',
'History contains relative paths only, never document contents or absolute paths. It uses private versioned length-prefixed metadata, bounded to eight paths, 2048 bytes per path, 32 directories and 16406 total bytes. Startup reads are bounded/nonblocking/no-follow. Writes reuse private exclusive candidates, complete writes, fsync, atomic rename and directory fsync. Hidden/internal note names are rejected by Files; hidden components, traversal and malformed history are refused. Reopening walks directory capabilities without following symlinks, checks a nonblocking regular-file target and reads at most 8 KiB.',
'',
'Rename updates exact/subtree paths; Trash removes those paths. Undo restores documents without inventing a new open. External missing/unsafe targets are pruned on attempted reopen, with Files state preserved. History is pathname-based: a regular replacement at the same relative path is the current target, not an inode-identity match. External renames are not watched. Corrupt regular metadata can recover on a valid open; blocked metadata cannot prevent an ordinary Files preview. Clear is logical removal, not secure erasure or deletion of documents.',
'',
'Each architecture passed 148 native checks: 28 Files/render, 28 search/navigation, 37 appearance/preferences and 55 Recent checks. The new tests cover codec limits/malformed data, private metadata, bounded MRU order, deduplication, reconstruction, clear persistence, nested UTF-8 paths, read-only draft preservation, rename/Trash/undo, component-prefix matching, stale/symlink/directory/FIFO targets, blocked/oversized metadata, descriptor stability and dark/light rendering.',
'',
'Actual QEMU workflows passed three boots per architecture. Existing Files/search/Trash/appearance/Settings IPC regressions passed. The first boot previews a saved note in Recent; the second boot verifies history persistence, previews a nested path, and clears history; the third boot verifies the empty list persisted while documents and appearance remain. Screenshots were visually inspected.',
'',
'Independent read-only audits checked ext4, exact document bytes, empty Trash, private ownership/modes, the exact empty history header, no temporary state files, 92 visible root entries, unchanged packages and controls/Wi-Fi/keytrace helpers, the repaired startup helper and three native payload copies. Before/after patch manifests also prove that the entire inherited personal directory was preserved. Nine settled RAM samples and six CPU intervals were collected per target.',
'',
'Resource observations (1 GiB RAM, 2 vCPUs, 1024x768, no NIC; bulk images/test data on USB-connected Macintosh HD2):']
for arch in ['amd64','arm64']:
 x=r['results'][arch];lines+=['',arch+':',f"Native executable: {x['native_bytes']:,} bytes; change from M10.3 {x['native_growth_bytes']:+,} bytes.",f"Idle kernel total-minus-available RAM median: {x['idle_ram_median_mib']:.2f} MiB; range {min(x['idle_ram_mib_samples']):.2f}–{max(x['idle_ram_mib_samples']):.2f} MiB.",f"Median RAM change from M10.3: {x['idle_ram_delta_median_mib']:+.2f} MiB.",f"Sampled idle aggregate guest CPU: {min(x['idle_cpu_busy_percent']):.2f}–{max(x['idle_cpu_busy_percent']):.2f}%.",f"Maximum native 90-entry search scan: {x['search_scan_max_us']/1000:.3f} ms.",f"Guest first-frame monotonic timestamps: {x['first_frame_monotonic_s']} seconds.",f"Recorded QEMU conditions: {x['gui_checks']} across three boots."]
lines+=['',
'All predeclared regression gates passed: executable growth <=24 KiB over M10.3, median idle RAM growth <=32 MiB, idle guest CPU <=3%, native 90-entry search scans <=500 ms. No packages, services, indexer, polling watcher or animation timer were added. ARM64 used HVF and x86-64 used TCG. File-size growth can be absorbed by ELF alignment padding; it is not a measure of code cost. RAM is not process RSS, and scan timing excludes QMP input pacing and display latency. Storage/cache/acceleration affect boot observations; these are not controlled physical or SSD benchmarks. Three-boot resource samples are compared against the two-boot M10.3 reference only as a coarse regression gate.',
'',
'Atomic state writing was generalized from a single preference byte to bounded complete writes while retaining all prior preference tests. File reads now preserve existing Files state on failure. Recent opening deliberately stays in a separate read-only preview to avoid accidentally targeting a different listed file when a directory reaches its listing cap. The third x86-64 pilot boot exposed an inherited nominal ten-second compositor-socket guard. Its failure stopped Weston just before the socket became ready. The repaired startup-only guard waits for readiness while checking the compositor is alive, with 1800 x 50 ms probes and a 150-second service start-job bound. Eight focused guard checks and a separate real QEMU delayed-start regression accompany the fresh normal runs. No unconditional production delay or idle process was added. The inherited shared-runtime-directory permission policy remains unchanged; its existing 0750-versus-XDG-0700 warning is not resolved here. Acceptance is limited to the recorded tests.',
'',
'M10.4 is verified in QEMU; M10 remains open. Physical ARM64 remains pending and the physical ThinkPad USB is unchanged. Secure compositor-enforced lock, external application notifications, broader input/scaling/accessibility and signed M9 desktop integration remain separate gates. Windows workflows were not re-certified here. Application themes retain their own presentation, and arbitrary power-loss recovery is not certified.',
'',
'Final retained HD2 profiles:','/Volumes/Macintosh HD2/ZunoOS/build/m10.4-fixed-amd64','/Volumes/Macintosh HD2/ZunoOS/build/m10.4-fixed-arm64',
'',
'These are diagnostic-derived development profiles with the preserved synthetic 90-note master fixture. Primary images are read-only; all QEMU writes were in retained separate overlays. The independent audit images hold the final test state. Parent manifests, source fingerprints and acceptance results accompany each profile. No private signing key is included.',
'',
'Reproduction: create fresh regular-file clones from the M10.3 masters on HD2 and the sentinel required by patch-m104-image.sh. In the retained storage builder run build-m104-native.sh ARCH, verify SDK source copies, then patch-m104-image.sh ARCH. It preserves the personal directory and refuses to repeat after successful patching. On the Mac run test_m104.py ARCH. Convert each stopped workflow overlay to its profile audit.img, then run audit-m104-state.sh ARCH in Linux. summarize_m104.py requires all suites, three-boot GUI records, independent audits, fingerprints and resource gates before acceptance.',
'',
'Raw evidence: outputs/zunoos/evidence/m10.4/verified-results.json and adjacent logs, screenshots and audit records.']
report=repo.parent/'ZunoOS_M10_4_Verified_Results_2026-11-14.txt';report.write_text('\n'.join(lines)+'\n')
external=Path('/Volumes/Macintosh HD2/ZunoOS/m10.4');external.mkdir(exist_ok=True);shutil.copyfile(report,external/report.name);shutil.copyfile(ev/'verified-results.json',external/'verified-results.json')
for arch in ['arm64','amd64']:
 d=repo/f'build/m10.4-fixed-{arch}';shutil.copyfile(ev/'verified-results.json',d/'M10.4-VERIFIED.json');shutil.copyfile(ev/'source-inputs.json',d/'source-inputs.json')
 (d/'README.txt').write_text('ZunoOS M10.4 QEMU development fixture: read-only Recent previews.\n90 inherited synthetic notes; no personal-directory reset.\nSee M10.4-VERIFIED.json and the verification report for scope.\nRetain the read-only master and all QCOW backing chains.\nPhysical ARM64 remains pending.\n')
 hashes={}
 for name in ['image.sha256','M10.4-VERIFIED.json','source-inputs.json','README.txt','parent-SHA256SUMS','user-tree-before-patch.json','user-tree-after-patch.json','vmlinuz','initrd.img','evidence.vfat']:
  p=d/name
  if p.is_file():hashes[name]=hashlib.sha256(p.read_bytes()).hexdigest()
 hashes['rootfs.ext4' if arch=='arm64' else 'zunoos-m8-thinkpad-bios.img']=(d/'image.sha256').read_text().split()[0]
 (d/'SHA256SUMS').write_text(''.join(f'{h}  {n}\n' for n,h in sorted(hashes.items())))
 for name in hashes:(d/name).chmod(0o444)
 (d/'SHA256SUMS').chmod(0o444)
print(report)
