#!/usr/bin/env python3
"""Publish M10.6 only after dual-target evidence acceptance."""
from pathlib import Path
import json,hashlib,shutil
repo=Path(__file__).resolve().parents[1];ev=repo/'evidence/m10.6';r=json.loads((ev/'verified-results.json').read_text());assert r['status']=='M10.6 verified in QEMU; M10 remains open'
lines=['ZunoOS M10.6 — keyboard focus and shortcut guide','Verified 14 November 2026','',
'Home, Quick Settings, Appearance and Power now support visible native keyboard focus, Tab/Shift+Tab, arrows, Home/End and Enter/Space activation. Focus wraps within each bounded panel. Initial forward Tab selects the first control; initial reverse Tab selects the last. Home default activation now opens Files. Pointer interaction hides the keyboard outline and keyboard navigation restores it. Real Shift state is forwarded by the existing Wayland/XKB input path.',
'',
'F1 or the Home guide control opens a two-page shortcut guide. F1/Escape or Close returns to the originating page and field. Tab/arrows/PageUp/PageDown and Next/Previous switch guide pages. Other launcher input and header/dock pointer actions are captured so the guide cannot save, Trash, edit, navigate away or change wallpaper behind itself. Files name, text, query, selection and directory remain intact. It is a help view, not a lock; compositor/application switching shortcuts retain their existing behavior.',
'',
'Power uses separately focused actions: selecting Suspend/Restart/Shut down only stages a choice. Repeating Enter on the same action cannot confirm it. Confirm must be selected separately and sends only one exact confirmed request; empty Confirm sends nothing. Cancel and opening other panels or Help clear an unconfirmed choice. This does not replace the existing save-your-work notice or add authentication.',
'',
'Each architecture passed 255 native checks: the earlier 192 Files/search/appearance/Recent/Quick Settings assertions, 62 new keyboard/guide checks, and the retained real-time streaming-deadline regression. Tests cover focus order/wrapping, pointer/keyboard entry/exit, guide input capture and draft restoration, durable settings, absent controls, an isolated real socket proving the power confirmation boundary, both palettes, every guide page, descriptor stability and no residual timer. The streaming-peer test was rerun against current sources and disconnected at the fixed approximately 70-second deadline.',
'',
'Actual QEMU workflows passed three clean boots per target. Each includes real Shift+Tab through Wayland/XKB, Home activation, both guide pages, guide capture around a real unsaved draft, focused Appearance/Quick controls, staged/repeated/cancelled power with no service request, and existing file creation/rename/Trash/undo/search/Recent-clear/persistence/Settings IPC/maximize regressions. Independent full virtual-byte comparisons materialized stopped test overlays into isolated audit images. Read-only ext4/data/package/payload audits verified 90 unchanged seed documents, exact saved bytes and private modes, empty Trash/history, preferences, unchanged packages/helpers and all native copies. Entire personal-directory manifests matched before and after patching. Actual screenshots were visually reviewed.',
'',
'Source review found Activity keyboard/header and Ctrl+2 routes retaining a pending power choice. They still required explicit confirmation. Those routes now clear it, with three additional regressions. Initial pilots were deliberately stopped and retained separately with source snapshots; their writable filesystems are not accepted. Corrected profiles were freshly cloned from unchanged M10.5 masters.',
'',
'Resource observations: 1 GiB guest RAM, two vCPUs, 1024x768, no NIC. ARM64 uses HVF and x86-64 uses TCG on the development Mac. Bulk images/test data reside on USB-connected Macintosh HD2.']
for arch in ['amd64','arm64']:
 x=r['results'][arch];lines+=['',arch+':',f"Native executable {x['native_bytes']:,} bytes; change from M10.5 {x['native_growth_bytes']:+,} bytes.",f"Idle guest RAM median {x['idle_ram_median_mib']:.2f} MiB; range {min(x['idle_ram_mib_samples']):.2f}–{max(x['idle_ram_mib_samples']):.2f} MiB; median change {x['idle_ram_delta_median_mib']:+.2f} MiB.",f"Idle guest CPU {min(x['idle_cpu_busy_percent']):.2f}–{max(x['idle_cpu_busy_percent']):.2f}%; maximum native 90-note search scan {x['search_scan_max_us']/1000:.3f} ms.",f"First-frame monotonic guest timestamps {x['first_frame_monotonic_s']} seconds.",f"Recorded GUI conditions {x['gui_checks']} over three boots."]
lines+=['',
'All predeclared gates passed: executable growth <=24 KiB, median idle RAM growth <=32 MiB over M10.5, sampled idle guest CPU <=3%, native 90-note search <=500ms. No package, service, indexer, watcher or idle/animation timer was added. RAM means kernel total-minus-available, not process RSS. ELF padding can absorb code growth. Boot observations vary with cache/I/O/acceleration and are not physical or SSD performance guarantees.',
'',
'Accepted profiles:','/Volumes/Macintosh HD2/ZunoOS/build/m10.6-fixed-amd64','/Volumes/Macintosh HD2/ZunoOS/build/m10.6-fixed-arm64',
'',
'Primary masters are read-only M8-derived diagnostic development fixtures with 90 inherited synthetic notes, separate from signed M9 slots. Retain all manifests, workflow/evidence overlays, isolated audit-export deltas and backing chains. No private signing keys are included. The inherited M10.4 startup repair is unchanged and audited; its separate delayed-start regression was not rerun/recounted. The shared-runtime XDG mode warning remains.',
'',
'M10.6 is verified in QEMU; M10 remains open. Physical ARM64 testing remains pending; the ThinkPad USB is unchanged. Keyboard access is limited to the named panels: this is not screen-reader/accessibility API, IME, international keyboard layout, every application, repeat-key behavior or display-scaling certification. Network/Audio/Windows pages retain their earlier controls and limitations. F10 on physical laptops may need Fn depending on firmware. Physical Wi-Fi/audio and Windows compatibility were not re-certified by these no-NIC QEMU fixtures. Authenticated lock, external notifications, broader input/accessibility/scaling and signed-slot integration remain open; arbitrary power-loss recovery is not certified.',
'',
'Reproduction: verify HD2 with start-storage-builder.py --check-storage; make fresh regular-file clones of retained M10.5 masters with .fresh-m106-clone sentinels. In the Linux storage builder run build-m106-native.sh for each architecture, verify SDK source copies, test-m106-deadline.sh and patch-m106-image.sh. On the Mac run test_m106.py ARCH. export-m106-audit.py uses isolated APFS clones and full virtual comparisons; audit-m106-state.sh inspects resulting audit.img read-only in Linux. summarize_m106.py gates source/native/GUI/audit/resource/visual evidence before report_m106.py publishes protected delivery files.',
'',
'Evidence: outputs/zunoos/evidence/m10.6/verified-results.json and adjacent source fingerprints, build/deadline/serial logs, screenshots and independent audits.']
report=repo.parent/'ZunoOS_M10_6_Verified_Results_2026-11-14.txt';report.write_text('\n'.join(lines)+'\n');external=Path('/Volumes/Macintosh HD2/ZunoOS/m10.6');external.mkdir(exist_ok=True)
for src,name in [(report,report.name),(ev/'verified-results.json','verified-results.json')]:shutil.copyfile(src,external/name)
for arch in ['arm64','amd64']:
 d=repo/f'build/m10.6-fixed-{arch}'
 for name,src in [('M10.6-VERIFIED.json',ev/'verified-results.json'),('source-inputs.json',ev/'source-inputs.json')]:shutil.copyfile(src,d/name)
 (d/'README.txt').write_text('ZunoOS M10.6 Keyboard focus and guide QEMU development fixture.\nRead-only master; 90 inherited synthetic notes preserved.\nRetain all overlays and backing chains. Physical ARM64 pending.\nSee M10.6-VERIFIED.json and verified results report for limits.\n')
 hashes={}
 for name in ['image.sha256','M10.6-VERIFIED.json','source-inputs.json','README.txt','parent-SHA256SUMS','user-tree-before-patch.json','user-tree-after-patch.json','vmlinuz','initrd.img','evidence.vfat']:
  p=d/name
  if p.is_file():hashes[name]=hashlib.sha256(p.read_bytes()).hexdigest()
 hashes['rootfs.ext4' if arch=='arm64' else 'zunoos-m8-thinkpad-bios.img']=(d/'image.sha256').read_text().split()[0]
 (d/'SHA256SUMS').write_text(''.join(f'{h}  {n}\n' for n,h in sorted(hashes.items())))
 for name in [*hashes,'SHA256SUMS']:(d/name).chmod(0o444)
print(report)
