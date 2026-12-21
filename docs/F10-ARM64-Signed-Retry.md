# F10 · Retrying the signed 1.3.17 update from recovered slot B

16 December 2026 · ARM64 QEMU 11.1.2 · HVF · 2 vCPUs · 1 GiB RAM

**Passed.** From F9’s recovered 1.3.16 desktop on B, the picker accepted the original signed 1.3.17 bundle. A booted directly and confirmed itself on the next start and two additional cold starts. Each time, the existing 7-Zip launcher opened the saved archive through FEX + Wine. No reinstallation was needed.

## Retry and boot sequence

The parent was the frozen F9 cold disk after automatic fallback and removal of the injected fault. Slot B is the unsigned F7 development derivative of 1.3.16. The signature covers the 1.3.17 update to A. The host rechecked the embedded CMS against the enrolled public certificates, original manifest and root image digest. The desktop picker saw just one bundle on a read-only share. The guest verified the manifest and payload before reporting the update ready in 18.07 seconds from submission.

The retry cleared A_TRY from 1 to 0. B_OK remained 1 and B_TRY remained 0. The original GRUB configuration was identical at all four inspection points. QEMU disk maps showed no writes to B during the retry. Neither system partition was written by the subsequent ordinary boots. Both full partition hashes matched F8. The previous trial left the same 1.3.17 system image on A. Matching hashes alone cannot distinguish a retry from the original staging. The [picker log](</Volumes/Macintosh HD2/ZunoOS/build/f10-r1/arm64/retry/boot.log>) also records a fresh installation worker, verified completion and reboot request.

| Start | Confirmed desktop | Launcher check | Evidence |
|---|---|---|---|
| Recovered B | 1.3.16 | Update staged | [Picker](</Volumes/Macintosh HD2/ZunoOS/build/f10-r1/arm64/retry/installed.png>) |
| First A | 1.3.17 | 6.71 s | [Archive](</Volumes/Macintosh HD2/ZunoOS/build/f10-r1/arm64/updated/inside.png>) |
| Cold A | 1.3.17 | 6.75 s | [Archive](</Volumes/Macintosh HD2/ZunoOS/build/f10-r1/arm64/cold/inside.png>) |
| Repeat cold A | 1.3.17 | 6.77 s | [Archive](</Volumes/Macintosh HD2/ZunoOS/build/f10-r1/arm64/repeat/inside.png>) |

Each ordinary start used a new QEMU process and child disk with one test-disk unlock. No update share or runtime installer was attached to the A boots. Each reached login and powered off cleanly. Times include window detection and text recognition. They exclude boot time.

## Data integrity

Read-only inspection compared recovered B, the staged retry, first confirmed A and cold A with F9’s saved record. All four retained the application registration and the exact hashes below. The ZIP passed CRC verification and contained only the original 44-byte journey.txt. On a separate instrumented child of cold A, the installed Windows 7z.exe tested and extracted it into a new directory. The extracted contents matched the original SHA-256. The repeat cold boot was an extra GUI check.

| Item | SHA-256 |
|---|---|
| FEX + Wine runtime | `99bcab9c465461ab9c6c7acf151308e93ad3efcea8c9ec26265f29b238ec3cba` |
| 7zFM.exe | `a12710799d5cb9b3076b86dd0f92d4a503b7062bc3efac62b7f4cb8a74e05931` |
| zuno.zip · 200 bytes | `0099e4efae0a9fa5e51e056b2952f97371a5935ddf1348e66ab9d5ee0ae68792` |
| journey.txt · 44 bytes | `f1441b5ef87fce781e2fe8763862cd3e8083fa54a5434ba738b71f7e83da41cf` |
| A · 1.3.17 | `a3569a49997ac9c8ac6212f3d44253fbb51ee455e9b0e2570dd3bf6948c22810` |
| B · 1.3.16 | `98830a59a2bf8ec107fc65168fe2bc5be1c7b521572b7caf44108c17db512fa0` |
| Signed manifest | `03c381ec08570f64bfa1b1a9838b0f7b09e97acd27ec539e2b367bd37d0f7b40` |
| Update bundle | `376cab4e4ea343ddbbd223cb9cb5961c62294e0cb3b513eddfa121b669f52b8f` |

[Input hashes](</Volumes/Macintosh HD2/ZunoOS/build/f10-r1/arm64/source.json>) · [Checkpoint comparison](</Volumes/Macintosh HD2/ZunoOS/build/f10-r1/arm64/audit-2/verified.json>) · [Windows extraction](</Volumes/Macintosh HD2/ZunoOS/build/f10-r1/arm64/extract-1/archive.txt>) · [Private test disks on Seagate](</Volumes/Seagate/ZunoOS-f10-r1/arm64>)

## Observations and limits

Wine logged `NtQueryInformationThread failed` in the following logs (cold). Its menu builder warning also appeared (updated, cold, repeat, extraction). The desktop checks opened the correct archive and showed the original filename. The warnings remain unresolved. No kernel panic, out-of-memory kill or fallback occurred in the desktop checks.

The first audit stopped before launching rescue because of a missing Python import. The corrected audit completed. During rescue startup, automatic fsck requested writes to the read-only rescue device and exited with status 8. F8’s separate offline read-only check of this exact rescue image recorded exit code 0. The four subject disks stayed read-only during inspection.

This qualifies the signed retry with 7-Zip on ARM64 QEMU. Physical ARM64 testing remains pending.
