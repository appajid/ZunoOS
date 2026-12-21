#!/usr/bin/env python3
"""Publish only after evidence-based M10.5 acceptance."""
from pathlib import Path
import json,hashlib,shutil
repo=Path(__file__).resolve().parents[1];ev=repo/'evidence/m10.5';r=json.loads((ev/'verified-results.json').read_text());assert r['status']=='M10.5 verified in QEMU; M10 remains open'
lines=['ZunoOS M10.5 — Quick Settings','Verified 14 November 2026','',
'Quick Settings opens from F5, the header or Home. It reuses the existing Rust controls service for an explicit Network/Audio snapshot, output-level requests (25/50/75 percent), mute toggle and Refresh. Shortcuts open the existing Network, Audio, Appearance and System Settings views. A desktop theme toggle uses existing private atomic preferences. F5/Escape returns to the previous view. Opening cancels an unconfirmed power action and preserves Files drafts, names, queries and folder location.',
'',
'The status view is labelled as the last explicit snapshot, never as live monitoring. Opening or requesting a control invalidates old status; only a complete successful STATUS reply with ordered nonempty sections enables it. Volume and mute replies are not interpreted as measured output. Hardware errors remain visible. There is no automatic polling or new service, package or idle timer. A disconnected service fails immediately. Requests remain single-flight; excess actions report busy instead of building a queue. Replies are capped at 16 KiB, deadlines are enforced even during incoming data, and timed-out/malformed protocol replies cannot report success. No Wi-Fi credentials or request bodies are logged.',
'',
'Both architectures passed 193 native checks: the 148 retained Files/search/appearance/Recent checks and 44 Quick Settings checks plus a real-time streaming-deadline regression. A continuously sending peer was disconnected at the fixed 70-second deadline on both architectures. The new suite uses an isolated real Unix socket to verify exact STATUS, volume and mute requests, busy handling, unavailable hardware errors, incomplete/malformed/oversized replies, recovery, snapshot invalidation, descriptor cleanup and no residual timer. It also tests keyboard/pointer navigation, Files-state preservation, durable theme reconstruction and both render palettes. Test socket injection is constructor-only; the production default remains /run/zuno-controls/socket.',
'',
'Three actual QEMU boots per architecture exercised earlier file creation/rename/Trash/undo, search, nested Recent previews, persistence/clear, appearance, Settings IPC and window controls. Quick Settings tested explicit status, volume/mute requests and failure feedback, refresh, Network/Audio links, theme toggles, native Settings launch/focus return and exit. Independent read-only audits verified ext4, 90 unchanged seed documents, exact saved-note/nested-file bytes, private metadata and modes, empty Trash/history after clear, unchanged packages/helpers and all native payload copies. Complete personal-directory manifests matched before and after patching. Screenshots were visually inspected.',
'',
'Measured observations: 1 GiB guest RAM, 2 vCPUs, 1024x768, no NIC; bulk images and tests on USB-connected Macintosh HD2. ARM64 uses HVF; x86-64 uses TCG.']
for arch in ['amd64','arm64']:
 x=r['results'][arch];lines+=['',arch+':',f"Native executable {x['native_bytes']:,} bytes; change from M10.4 {x['native_growth_bytes']:+,} bytes.",f"Idle guest RAM median {x['idle_ram_median_mib']:.2f} MiB; range {min(x['idle_ram_mib_samples']):.2f}–{max(x['idle_ram_mib_samples']):.2f} MiB; median change {x['idle_ram_delta_median_mib']:+.2f} MiB.",f"Idle CPU sampled {min(x['idle_cpu_busy_percent']):.2f}–{max(x['idle_cpu_busy_percent']):.2f}%; maximum native 90-note search scan {x['search_scan_max_us']/1000:.3f} ms.",f"Guest first-frame timestamps {x['first_frame_monotonic_s']} seconds.",f"Recorded GUI conditions {x['gui_checks']} across three boots."]
lines+=['',
'All predeclared gates passed: executable growth <=24 KiB, median idle RAM growth <=32 MiB over M10.4, idle guest CPU <=3%, native 90-note search <=500ms. RAM means kernel total-minus-available, not process RSS. Binary size can absorb changes in alignment padding. Boot/cache/storage and different QEMU acceleration limit comparisons; these are observations, not physical performance guarantees.',
'',
'The inherited M10.4 startup readiness repair is retained byte-for-byte and audited; no startup change or forced compositor delay was introduced. Its earlier delayed-start results are prior evidence, not new M10.5 runs. The inherited shared-runtime-directory 0750-versus-XDG-0700 warning remains. Physical sound quality, mixer availability, Wi-Fi connectivity/resume and x86 Windows applications were not re-certified by these no-NIC QEMU tests. The UI controls card 0 Master; devices without that mixer can return unavailable. There is no automatic hardware discovery, Bluetooth, brightness, battery panel or notification server in this increment.',
'',
'M10.5 is verified in QEMU; M10 remains open. Physical ARM64 testing remains pending. The ThinkPad USB is unchanged. Authenticated compositor-enforced lock, external notifications, broader input/scaling/accessibility, signed M9 integration and physical validation remain separate gates. These are M8-derived diagnostic development profiles, not production release or signed-slot images. Arbitrary power-loss durability is not certified.',
'',
'Accepted read-only HD2 masters:','/Volumes/Macintosh HD2/ZunoOS/build/m10.5-release-amd64','/Volumes/Macintosh HD2/ZunoOS/build/m10.5-release-arm64',
'',
'Retain masters, all overlays and backing chains, parent manifests and source fingerprints. Test writes are in separate workflow overlays; independent audit.img files represent stopped final test state. No private signing key is included.',
'',
'Reproduction: verify storage with start-storage-builder.py --check-storage, clone retained M10.4 masters to fresh M10.5 profile names on HD2 and create the .fresh-m105-clone sentinel. In the Linux storage builder run build-m105-native.sh and patch-m105-image.sh for each architecture. On the Mac run test_m105.py ARCH. export-m105-audit.py creates isolated APFS clones and compares the full virtual workflow contents after materializing an audit image; audit-m105-state.sh inspects that image read-only in Linux. summarize_m105.py gates both native suites, source provenance, GUI/serial hashes, disk audits and measurements before producing verified-results.json.',
'',
'Evidence: outputs/zunoos/evidence/m10.5/verified-results.json with adjacent source fingerprints, serial logs, screenshots, filesystem audits and delivery checks.']
report=repo.parent/'ZunoOS_M10_5_Verified_Results_2026-11-14.txt';report.write_text('\n'.join(lines)+'\n');external=Path('/Volumes/Macintosh HD2/ZunoOS/m10.5');external.mkdir(exist_ok=True)
for src,name in [(report,report.name),(ev/'verified-results.json','verified-results.json')]:shutil.copyfile(src,external/name)
for arch in ['arm64','amd64']:
 d=repo/f'build/m10.5-release-{arch}'
 for name,src in [('M10.5-VERIFIED.json',ev/'verified-results.json'),('source-inputs.json',ev/'source-inputs.json')]:shutil.copyfile(src,d/name)
 (d/'README.txt').write_text('ZunoOS M10.5 Quick Settings QEMU development fixture.\nRead-only master; 90 inherited synthetic notes preserved.\nRetain all overlays and backing chains. Physical ARM64 pending.\nSee M10.5-VERIFIED.json and verified results report for limits.\n')
 hashes={}
 for name in ['image.sha256','M10.5-VERIFIED.json','source-inputs.json','README.txt','parent-SHA256SUMS','user-tree-before-patch.json','user-tree-after-patch.json','vmlinuz','initrd.img','evidence.vfat']:
  p=d/name
  if p.is_file():hashes[name]=hashlib.sha256(p.read_bytes()).hexdigest()
 hashes['rootfs.ext4' if arch=='arm64' else 'zunoos-m8-thinkpad-bios.img']=(d/'image.sha256').read_text().split()[0]
 (d/'SHA256SUMS').write_text(''.join(f'{h}  {n}\n' for n,h in sorted(hashes.items())))
 for name in [*hashes,'SHA256SUMS']:(d/name).chmod(0o444)
print(report)
