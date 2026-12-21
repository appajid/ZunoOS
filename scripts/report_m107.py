#!/usr/bin/env python3
"""Publish M10.7 only after evidence-based acceptance."""
from pathlib import Path
import json,hashlib,shutil
from datetime import datetime
repo=Path(__file__).resolve().parents[1];ev=repo/'evidence/m10.7';r=json.loads((ev/'verified-results.json').read_text());assert r['status']=='M10.7 verified in QEMU; M10 remains open'
lines=['ZunoOS M10.7 — Network and Audio keyboard access','Verified '+datetime.fromisoformat(r['date']).strftime('%-d %B %Y'),'',
'Network now has six focused controls: Interface, SSID, masked Password, Connect, Disconnect and Refresh. Tab/Shift+Tab moves between them. Enter in a field advances without sending; Connect must be separately activated with Enter/Space or pointer. Escape leaves an active field; Escape again returns Home. Text editing appends characters and supports UTF-8-safe Backspace, with 32-byte interface/SSID and 63-byte password entry caps. Unrelated Files shortcuts and control text cannot edit the form or personal drafts.',
'',
'Frontend validation rejects invalid interface syntax, traversal/NUL, empty or oversized SSIDs, invalid/control UTF-8 text and passwords outside 8-63 bytes. The existing Rust helper remains authoritative for interface existence and hardware operations. Requests use its existing bounded hex-encoded protocol. Busy, invalid and unavailable-before-send requests retain the password draft. A complete accepted local transport send empties the field, even if the service later rejects the request: that is not evidence of a connection or secure erasure of allocated memory. No request bodies or passwords are logged. No scanning, enterprise/open Wi-Fi, WPA3 or automatic device discovery was added.',
'',
'Audio now has keyboard focus for Requested level, Mute and Refresh. With the slider focused, Left/Right adjusts by five and Home/End chooses 0/100 without sending. Enter/Space explicitly applies the bounded target. Tab/Shift+Tab moves focus. Pointer slider behavior still applies immediately, within actual slider bounds. Outside clicks and button gaps send nothing. The displayed percentage is labelled requested, not measured; unavailable card 0 Master operations report failure without claiming working output. Existing network/audio hardware helpers are unchanged.',
'',
'F1 now has three bounded pages, including Network/Audio instructions. Keyboard/pointer guide navigation preserves the originating field and personal draft. A new regression reproduced a lazy-focus recovery error after clicking Next in Help: the password field returned, but the next Tab restarted at Interface. Focus initialization now follows a restored Network field. The pre-fix source, failing test and log are retained. Strict compilation also caught a misleading-indentation warning, corrected before testing images. No OS image had been patched when these fixes were made.',
'',
'Each architecture passed 309 native checks: the earlier 254 desktop assertions, 54 new Network/Audio form/socket/secret/bounds/guide/render checks and the retained real-time streaming-deadline regression. Isolated real Unix peers verified exact hex UTF-8 Wi-Fi requests, accepted-send clearing, busy retention, service errors, Disconnect/Refresh, explicit bounded volume/mute requests, pointer behavior, no action during slider adjustment, descriptor cleanup and no residual timer. Both palettes and the third guide page rendered in both SDKs. The streaming peer was rerun against current sources and stopped at the existing approximately 70-second deadline.',
'',
'An initial GUI pilot used a checkpoint expecting a focus log that the field-Enter path does not emit. The runner now verifies the visible Connect outline and absence of a service request before explicit activation. Partial pilots and their overlays were preserved separately; the OS sources and master images were unchanged for that correction.',
'',
'Three actual QEMU boots per target exercised legacy Files/search/Trash/Recent/appearance/keyboard/power/Settings IPC workflows plus real Network typing, masked password display, Shift+Tab, field advance without send, guide capture, accepted request/error feedback for synthetic absent interface zuno0, refresh, Audio 0/100/90 target editing without auto-apply, explicit apply/mute errors and refresh. Serial logs were checked for absence of the synthetic password and its wire hex. No physical Wi-Fi connection or sound playback is implied by these no-NIC/no-audio fixtures.',
'',
'Independent complete virtual-byte comparisons materialized stopped workflow overlays into isolated audit images. Read-only ext4/data/package/payload checks verified all 90 original seed documents, exact saved-note/nested-file bytes, private metadata/modes, empty history/Trash, persisted preferences, unchanged packages/helpers and three native payload copies. Complete personal-directory manifests before/after patching matched. Network/Audio and guide screenshots spanning both architectures were visually inspected; native render checks separately cover both palettes.',
'',
'Resource observations: 1 GiB guest RAM, two vCPUs, 1024x768, no NIC; ARM64 HVF and x86-64 TCG on the development Mac. Bulk images and test data on USB-connected Macintosh HD2.']
for arch in ['amd64','arm64']:
 x=r['results'][arch];lines+=['',arch+':',f"Native executable {x['native_bytes']:,} bytes; change from M10.6 {x['native_growth_bytes']:+,} bytes.",f"Idle guest RAM median {x['idle_ram_median_mib']:.2f} MiB; range {min(x['idle_ram_mib_samples']):.2f}–{max(x['idle_ram_mib_samples']):.2f} MiB; median change {x['idle_ram_delta_median_mib']:+.2f} MiB.",f"Sampled idle guest CPU {min(x['idle_cpu_busy_percent']):.2f}–{max(x['idle_cpu_busy_percent']):.2f}%; maximum native 90-note search scan {x['search_scan_max_us']/1000:.3f} ms.",f"First-frame monotonic guest timestamps {x['first_frame_monotonic_s']} seconds.",f"Recorded GUI conditions {x['gui_checks']} across three boots."]
lines+=['',
'All predeclared gates passed: native executable growth <=24 KiB, median idle RAM growth <=32 MiB over M10.6, idle guest CPU <=3%, native 90-note search <=500ms. No package, service, indexer, polling watcher or animation/idle timer was added. The frontend remains C++ and reuses existing Rust services. RAM is kernel total-minus-available, not process RSS. ELF padding can absorb code growth. Boot/storage/cache and different QEMU accelerations limit comparisons: these observations are not physical or SSD speed guarantees.',
'',
'Accepted read-only HD2 masters:','/Volumes/Macintosh HD2/ZunoOS/build/m10.7-release-amd64','/Volumes/Macintosh HD2/ZunoOS/build/m10.7-release-arm64',
'',
'Preserve masters, manifests, workflow/evidence overlays, isolated audit-export deltas and all backing paths. These are M8-derived diagnostic development fixtures with 90 synthetic notes, separate from signed M9 slots; no private signing keys are included. The M10.4 startup helper is unchanged and audited; earlier delayed-start tests were not rerun/recounted. The inherited shared-runtime XDG mode warning remains.',
'',
'M10.7 is verified in QEMU; M10 remains open. Physical ARM64 testing stays pending; the ThinkPad USB is unchanged. Physical Wi-Fi/sound and Windows applications were not re-certified. Mac application support is not implemented. Output is still card 0 Master. Form editing is append/Backspace, without full caret selection, clipboard/IME or every-layout certification. This does not add a screen-reader/accessibility API or secure lock; external notifications, broader input/scaling and signed-slot integration remain open. Clean reboot persistence is verified; arbitrary power-loss behavior is not.',
'',
'Reproduction: verify HD2 with start-storage-builder.py --check-storage, clone retained M10.6 fixed masters under fresh m10.7-release names with .fresh-m107-clone sentinels. In Linux run build-m107-native.sh for each architecture, compare SDK source copies, test-m107-deadline.sh and patch-m107-image.sh. On the Mac run test_m107.py ARCH, then export-m107-audit.py for isolated full disk comparison. In Linux audit-m107-state.sh reads audit.img without changes. summarize_m107.py requires source/native/GUI/audit/visual/resource evidence before report_m107.py publishes protected artifacts.',
'',
'Evidence: outputs/zunoos/evidence/m10.7/verified-results.json with source fingerprints, native/deadline/serial logs, screenshots, pre-fix regression evidence and independent audits.']
report=repo.parent/f"ZunoOS_M10_7_Verified_Results_{r['date']}.txt";report.write_text('\n'.join(lines)+'\n');external=Path('/Volumes/Macintosh HD2/ZunoOS/m10.7');external.mkdir(exist_ok=True)
for src,name in [(report,report.name),(ev/'verified-results.json','verified-results.json')]:shutil.copyfile(src,external/name)
for arch in ['arm64','amd64']:
 d=repo/f'build/m10.7-release-{arch}'
 for name,src in [('M10.7-VERIFIED.json',ev/'verified-results.json'),('source-inputs.json',ev/'source-inputs.json')]:shutil.copyfile(src,d/name)
 (d/'README.txt').write_text('ZunoOS M10.7 Network and Audio keyboard QEMU development fixture.\nRead-only master; 90 inherited synthetic notes preserved.\nRetain all overlays and backing chains. Physical ARM64 pending.\nSee M10.7-VERIFIED.json and verified results report for limits.\n')
 hashes={}
 for name in ['image.sha256','M10.7-VERIFIED.json','source-inputs.json','README.txt','parent-SHA256SUMS','user-tree-before-patch.json','user-tree-after-patch.json','vmlinuz','initrd.img','evidence.vfat']:
  p=d/name
  if p.is_file():hashes[name]=hashlib.sha256(p.read_bytes()).hexdigest()
 hashes['rootfs.ext4' if arch=='arm64' else 'zunoos-m8-thinkpad-bios.img']=(d/'image.sha256').read_text().split()[0]
 (d/'SHA256SUMS').write_text(''.join(f'{h}  {n}\n' for n,h in sorted(hashes.items())))
 for name in [*hashes,'SHA256SUMS']:(d/name).chmod(0o444)
print(report)
