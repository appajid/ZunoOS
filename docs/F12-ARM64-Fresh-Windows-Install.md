# F12 · Fresh Windows support and 7-Zip on signed 1.3.17

16 December 2026 · ARM64 QEMU · HVF · 2 vCPUs · 1 GiB RAM

**Passed.** The clean ARM64 installation accepted the signed update. From the 1.3.17 desktop, System Settings installed FEX + Wine, Files installed 7-Zip 26.06 x64, and the launcher opened it. After a cold boot, the launcher opened the saved ZIP with the original member. The installed Windows command-line tool verified the archive and extracted the exact original bytes.

## Starting state

The starting disk came from the earlier clean 1.3.16 B rehearsal. It is independent of the Windows app disks from F7 through F11. This run installed the runtime and app from scratch. It reused the existing base OS installation.

The host checked the clean-install inventory and read-only backing chain, verified the 1.3.17 CMS and compared the embedded signature with the offline signer’s output. The desktop picker on B verified the manifest and payload and staged A. Rescue read both full partitions before writing any test input. They matched the signed A reference and the stock B reference. Subsequent disk maps showed no further writes to either root.

A read-only inspection of encrypted storage found no Windows workspace, Wine drive, FEX + Wine package, 7-Zip installer or installed 7-Zip executable. The harness then copied just the pinned installer to the Files directory on a private overlay. Settings showed Windows support was off. Only the runtime installation boot had the optional read-only package attached.

[Picker confirmation](</Volumes/Macintosh HD2/ZunoOS/build/f12-r1/arm64/update-1/installed.png>) · [Preinstall checks](</Volumes/Macintosh HD2/ZunoOS/build/f12-r1/arm64/prepare-1/inspection.log>) · [Settings before install](</Volumes/Macintosh HD2/ZunoOS/build/f12-r1/arm64/runtime-1/panel.png>)

## Measured results

| Check | Observed | Evidence |
|---|---|---|
| Settings installation | 3.19 s to confirmation | [Installed](</Volumes/Macintosh HD2/ZunoOS/build/f12-r1/arm64/runtime-1/result.png>) |
| Files search, double-click and guided installation | 40.23 s total | [Review](</Volumes/Macintosh HD2/ZunoOS/build/f12-r1/arm64/guided-1/installer-review.png>) |
| Confirm to installed, guest log | 34.14 s | [Events](</Volumes/Macintosh HD2/ZunoOS/build/f12-r1/arm64/guided-1/boot.log>) |
| First launch from the new icon | 6.73 s | [Window](</Volumes/Macintosh HD2/ZunoOS/build/f12-r1/arm64/guided-1/opened3.png>) |
| Launch after cold boot | 6.73 s | [Saved archive](</Volumes/Macintosh HD2/ZunoOS/build/f12-r1/arm64/cold-1/inside.png>) |

One run per timing. Launch checks include toolbar recognition and exclude boot. Neither the first app install nor the ordinary cold boot used an attached runtime installer, host share or debug console. Each ordinary session shut down cleanly. The signed A root was confirmed on every 1.3.17 boot.

The runtime file uses 233.04 MiB. Guest du recorded 106.39 MiB for the Wine prefix including 7-Zip before archive creation. This excludes the separate user installer and VM disk overhead. The guest reported 512 MiB of ZRAM. The systemd service reported a peak of 385.9M (swap: 216.3M) during creation and 393.4M (swap: 275.5M) during test and extraction. These are per-operation readings. They do not measure whole-VM idle memory.

## Saved data

Two instrumented child boots ran the installed x64 7z.exe under the Windows app account. The first created a new zuno.zip from a 44-byte journey.txt and removed the input file. A normal cold boot in between reopened the ZIP graphically from the launcher. The second instrumented boot tested and extracted to a new folder. Both commands succeeded. The archive hash stayed identical, and the extracted file matched the original. The Windows executable and runtime hashes matched before and after the cold boot.

[Create](</Volumes/Macintosh HD2/ZunoOS/build/f12-r1/arm64/create-1/archive.txt>) · [Persistent icon](</Volumes/Macintosh HD2/ZunoOS/build/f12-r1/arm64/cold-1/initial.png>) · [Test and extract](</Volumes/Macintosh HD2/ZunoOS/build/f12-r1/arm64/extract-1/archive.txt>) · [Readback](</Volumes/Macintosh HD2/ZunoOS/build/f12-r1/arm64/extract-1/readback.txt>)

| Item | SHA-256 |
|---|---|
| Signed manifest | `03c381ec08570f64bfa1b1a9838b0f7b09e97acd27ec539e2b367bd37d0f7b40` |
| A · 1.3.17 | `a3569a49997ac9c8ac6212f3d44253fbb51ee455e9b0e2570dd3bf6948c22810` |
| B · 1.3.16 | `eef45980d5168d2cc976de6a1c9d066f04a89c4bb677dfff5d66b9dfcc8e5b67` |
| FEX + Wine | `99bcab9c465461ab9c6c7acf151308e93ad3efcea8c9ec26265f29b238ec3cba` |
| Installer | `9b697f65ecc2d9b0152f5ee96d72dde522a7827690349d9307935dacf40f42ec` |
| 7zFM.exe | `a12710799d5cb9b3076b86dd0f92d4a503b7062bc3efac62b7f4cb8a74e05931` |
| zuno.zip | `dc08beea4ba1a499f8fda6409a6a8bde04695968d669df968cdc8efd3897a899` |
| journey.txt | `f1441b5ef87fce781e2fe8763862cd3e8083fa54a5434ba738b71f7e83da41cf` |

## Limits and diagnostics

Wine reported OLE/RPC, SetupAPI, menu-builder, missing GnuTLS and 32-bit rundll32 diagnostics during initialization. The x64 offline archive workflow succeeded. Windows networking, certificate handling, 32-bit software and other applications remain unqualified. No signed payload or optional package was modified. No desktop boot reported a kernel panic, OOM kill or fallback.

The logs retain early firmware messages and the systemd bpf-restrict-fs load warning. The automatic filesystem check on read-only rescue media requested write access and returned status 8. The earlier independent read-only check of the same rescue image returned 0. This test does not assess filesystem isolation.

[Private VM disks](</Volumes/Seagate/ZunoOS-f12-r1/arm64>) · [Input inventory](</Volumes/Macintosh HD2/ZunoOS/build/f12-r1/arm64/source.json>)

Physical ARM64 testing remains pending.
