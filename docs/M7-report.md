# ZunoOS M7 Windows Application Verification

7 Zip 26 06 x64 on the optional Wine runtime

13 November 2026 | Verified x86-64 QEMU compatibility proof

M7 verifies one Windows application with a documented footprint limitation: the official 7-Zip 26.06 x64 installer running through Debian Wine 10.0 on ZunoOS. Three fresh-prefix boots install the app, launch its visible Windows File Manager, save and reopen a ZIP through real input, verify the extracted document, and run the vendor uninstaller. Independent ZIP parsing confirms the saved bytes. A separate ordinary boot repeats the native desktop workflow.

### Median measured results

| Metric | x86-64 |
| --- | --- |
| Optional desktop idle RAM MiB | 203.17 |
| RAM with Windows File Manager open MiB | 372.55 |
| RAM after uninstall with prefix retained MiB | 229.82 |
| RAM after explicit prefix reset MiB | 210.75 |
| Aggregate compatibility process PSS MiB | 139.50 |

RAM is (MemTotal minus MemAvailable) / 1024. Each phase has three samples five seconds apart; each target value is the median across three boots. PSS counts every dedicated compatibility-UID process, including Wine services and the test launcher. It overlaps system accounting. These are emulated virtual-device results, not physical device or native Windows benchmarks.

The original 128 MiB aggregate Wine PSS target is not met. This is a verified functional proof with that optimization target still open; it is not a claim that every original resource target passed.

### Acceptance boundary

The accepted cohort has 36 RAM samples, 21 measured scanouts, three vendor installations/uninstalls, three GUI saves/reopens and three independently verified ZIP round trips. Each run checks registration removal, failed launch of the removed executable, zero remaining Wine processes and user-data preservation. This is a fixed-app compatibility proof, not general Windows support or a launcher-integrated application catalog.

## 1 Windows installation and archive save

![Measured run 1 selecting ZIP format and result.zip in the Windows Add to Archive dialog](../evidence/m7/run1-zip-dialog.png)

The official PE32+ x86-64 installer is pinned by SHA256 and runs silently as Linux UID 992 inside a private Wine C drive. The installed File Manager, console tool and uninstaller have independently checked PE signatures and AMD64 machine fields. Installer files, the Windows uninstall registration and the 26.06 version output are checked before GUI input.

The host supplies only USB keyboard/tablet input through QEMU. The File Manager selects sample.txt, opens Add to Archive, chooses ZIP and saves result.zip. The test sets the vendor File Manager Position preference to maximized for repeatable input and launches it directly, avoiding Windows start.exe helper processes. Wine uses its native Wayland driver; its mapped driver is verified from the actual process.

No Xwayland, wine32, Mono, Gecko, DXVK or compatibility-manager daemon is added. Wayland provides keyboard/pointer input; Windows USB/HID compatibility is not covered.

## 2 Reopen round trip and uninstall

![Measured run 1 reopening the GUI-created ZIP in the Windows File Manager](../evidence/m7/run1-reopened.png)

After saving, the first File Manager closes. The installed Windows console tool tests and extracts the ZIP, and Linux cmp verifies the extracted bytes. A new File Manager opens that same saved archive. The host separately decodes the archive exported in the serial evidence and verifies its directory, CRC and the exact 52-byte UTF-8 document with Python zipfile. No Linux archiver substitutes for the Windows save operation.

The vendor Uninstall.exe runs silently. Checks confirm the executable payload and Windows uninstall registration disappear; attempting to launch the removed File Manager fails. The saved ZIP and original document remain. Wine processes then exit completely. Uninstall leaves the Wine prefix, which is measured separately.

The final test-only profile reset first moves the original document and saved ZIP outside the prefix, then removes the prefix and measures RAM again. This reset is a separate operation, not a claim that the vendor uninstaller removes Wine or its user state. The independently verified ZIP artifacts are retained under evidence/m7/runN-result.zip.

## 3 Optional footprint and isolation

| Disk or runtime item | Measured value |
| --- | --- |
| M6 base occupied ext4 MiB | 930.75 |
| M7 optional image occupied ext4 MiB | 1702.22 |
| Additional occupied image MiB | 771.47 |
| Allocated test image MiB | 3072 |
| Windows application payload MiB | 5.86 |
| Fresh installed Wine prefix MiB | 778.89 |
| Prefix retained after app uninstall MiB | 773.05 |
| Runtime packages | 354 total; 33 additions |

Wine64 and fonts-wine are installed with --no-install-recommends from the existing pinned Debian snapshot. Every existing package keeps its exact version. Downloaded package indexes are removed, saving about 87 MiB compared with the earlier candidate. SDKs, compiler roots, raw disks and the vendor installer cache are excluded from the source archive. The image figure is offline and excludes the first-boot prefix; the 3072 MiB allocation is a fixture size, not the occupied payload.

The app itself is small, but Wine and its prefix are substantial. Keeping this payload optional preserves the M6 baseline. No Windows compatibility change is applied to the ARM64 image. First-party C++ and Rust binaries remain byte-for-byte unchanged; the new scripts are build/test orchestration.

### Isolation verified

A dedicated locked identity has a per-app prefix, owner-only state/cache/runtime directories, a read-only system, private temporary storage and a private network namespace. The guest has no NIC, host shared folder or real disk. The default Z drive is removed; native document/state paths are hidden. Actual process credentials, zero capabilities, NoNewPrivileges and separate mount/network namespaces are checked. Wine and shared Wayland access do not establish a comprehensive hostile-app sandbox.

## 4 Repeated results and corrections

| Run | Idle MiB | App open | Uninstalled | Prefix reset | Wine PSS |
| --- | --- | --- | --- | --- | --- |
| run1 | 207.18 | 376.70 | 229.82 | 210.08 | 139.50 |
| run2 | 203.17 | 372.55 | 244.96 | 218.00 | 141.51 |
| run3 | 201.52 | 370.95 | 226.36 | 210.75 | 136.77 |

All four phases remain below 650 MiB system RAM and below 5 MiB within-window spread, with at least 95 percent idle plus I/O wait. The 128 MiB aggregate warm PSS target remains unmet and is reported as an open optimization item. Both post-uninstall and post-reset phases have zero compatibility processes. The 32 MiB growth gate applies to complete profile reset, not ordinary uninstall with the prefix retained. No drop_caches operation is used. Three short runs do not establish long-duration leak freedom or compression-peak memory.

### Issues fixed and limits retained

Pilots exposed an unwritable font cache, installer invocation outside C after removal of Z, missing window-control glyphs, unnecessary start.exe helpers, overlapping Wine initialization sessions, and Wine initialization overhead. These were corrected before the accepted image. Disabling guest device drivers did not improve PSS and was removed. Collector prefix-variable scope, split PE-header logging, the Add shortcut and the dialog-color detector were corrected as well.

The original three-phase pilot completed functionality but exceeded the after-uninstall +32 MiB target despite having zero Wine processes. That target was not met. The revised protocol preserves the retained-prefix phase and adds an explicit reset phase; both values are published. Earlier pilots remain excluded. Wine still emits initialization COM/RPC/SetupAPI and absent-32-bit-helper diagnostics; raw logs and per-run diagnostic lists retain them. The functional workflow passes with the PSS limitation; the runtime is not error-free or generally Windows-compatible.

### Tests and independent checks

Eight host tests, 32 existing desktop evidence cases and 22 M7 evidence cases pass. The audit re-parses closed logs, verifies source/image/log/pixel hashes and independently reads the GUI-created ZIPs. It rejects altered RAM data and a corrupt scanout. A full native desktop workflow passes on the optional image without the M7 collector. Post-suite checks verify unchanged M7 and M6 golden images. The extracted download is audited again.

## 5 Reproduction and compatibility limits

QEMU 11.1.2 TCG, x86-64 q35/CPU max, two vCPUs, 1024 MiB, 1024 by 768 Pixman, virtio GPU/block and USB keyboard/tablet. Tests use snapshot disks and no NIC. Host: Apple M2 Max, macOS 27.0.1, 12 logical CPUs and 32 GiB RAM. The builder is off before the sequential accepted cohort. Initial settling is 30 seconds; app-open, retained-prefix uninstall and prefix-reset phases settle for ten seconds each. Each phase has three samples five seconds apart. Hash reads warm host caches; other host activity is uncontrolled.

### Build and verify

Follow docs/builder.md for the disposable Linux builder and verified M6 x86-64 base. Download the official installer into cache/m7 and check config/windows/app.lock.json. In Linux, choose a fresh output path:

```sh
sh scripts/build-m7.sh VERIFIED_M6_DIR NEW_M7_DIR
sh scripts/audit-m7-image.sh VERIFIED_M6_DIR NEW_M7_DIR
```

Export the image and sidecars to build/m7-verified-amd64, stop the transfer server and power off the builder. Then run:

```sh
python3 scripts/run-windows-suite.py evidence/m7-repeat
python3 scripts/audit_windows.py evidence/m7-repeat --self-test
python3 scripts/test_windows_analysis.py
```

### Compatibility boundary

Verified: 7-Zip 26.06 x64, silent vendor install/uninstall, native Wayland File Manager, a small ZIP save/reopen/extract round trip, and the documented cleanup. Not verified: other versions/apps, 32-bit Windows apps, Office, .NET/Mono, browsers, drivers, USB/HID, games/DirectX, Internet use, shell integration/file associations, encrypted or large archives, physical hardware, Windows apps on ARM64/mobile, or Mac apps. There is no Windows app tile in the launcher yet; the fixed app is exercised by an opt-in test unit.

### Provenance

Production input commit: 7f51d20a6f9a5ebaf427e08ed811260dbaa36504. The archive retains source, package/source inventories, installer identity pin, read-only image audit, rejected pilots, raw serial logs, scanouts, ZIP artifacts, JSON and CSV. The official HTTPS installer hash identifies the tested bytes; an independent Authenticode/publisher signature was not verified. Frozen inputs do not establish bit-for-bit image reproducibility. No desktop release date is committed.

[Official 7 Zip download and version](https://www.7-zip.org/)

[Debian Wine64 package](https://packages.debian.org/trixie/wine64)

[Wine 10 native Wayland release notes](https://list.winehq.org/hyperkitty/list/wine-announce%40list.winehq.org/thread/JN2HC7JA7DUGMRJBAD7RPYLE65K3MAFQ/)
