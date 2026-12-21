# F9 · Automatic recovery after a failed 1.3.17 boot

15 December 2026 · ARM64 QEMU 11.1.2 · HVF · 2 vCPUs · 1 GiB guest RAM

**Passed.** The signed 1.3.17 trial on A failed its desktop health check. ZunoOS restarted once, chose B automatically and confirmed 1.3.16. After removal of the fault a separate cold boot chose B directly. The existing 7-Zip 26.06 x64 icon opened the saved archive on both boots. No runtime or application reinstall was needed.

## What the test exercised

The frozen parent was F8's signed desktop-picker installation, before A's first boot. The parent disk, bundle and signed manifest were rechecked against the F8 evidence. The host verified the enrolled update certificate, revocation list and exact CMS contents. The original F7 1.3.16 B image is an unsigned development derivative. Only the 1.3.17 update was signed.

On an isolated Seagate overlay, the test disabled zuno-session.service only for A through a temporary boot parameter. It made no slot selection and changed neither system partition. In one QEMU process, A recorded a health failure and a restart request without confirmation. B was then selected and confirmed. The harness supplied the encrypted test disk unlock at each boot. Neither ordinary app test used a QA console or a host file share.

| Check | Observed |
|---|---|
| Automatic restart | A → B, one restart and no confirmation of A |
| Boot state after recovery | A_TRY=1, B_OK=1, B_TRY=0 |
| Follow-up boot | B directly, no second failure |
| Launcher verification after fallback | 8.38 s |
| Launcher verification after cold boot | 8.44 s |

The timing includes window detection and text recognition. It excludes boot time. The cold boot used a new child with the original GRUB file restored byte for byte while preserving the bootloader's recorded decisions. The clean, frozen [recovered disk](</Volumes/Seagate/ZunoOS-f9-r1/arm64/cold.qcow2>) depends on its retained ancestors. It is a private test disk.

## Persistence

Read-only inspection of the original baseline, staged disk, recovered B and final B cold boot found the registration marker and identical SHA-256 values at all four checkpoints. The ZIP passed CRC checks and its only member matched the original 44 bytes. A separate instrumented child of the cold disk also ran the installed Windows 7z.exe through FEX and Wine to test and extract the archive into a fresh directory. Its output and member digest matched. Both full 1 GiB system partitions matched F8.

| Item | SHA-256 |
|---|---|
| FEX + Wine | `99bcab9c465461ab9c6c7acf151308e93ad3efcea8c9ec26265f29b238ec3cba` |
| 7zFM.exe | `a12710799d5cb9b3076b86dd0f92d4a503b7062bc3efac62b7f4cb8a74e05931` |
| zuno.zip · 200 bytes | `0099e4efae0a9fa5e51e056b2952f97371a5935ddf1348e66ab9d5ee0ae68792` |
| journey.txt · 44 bytes | `f1441b5ef87fce781e2fe8763862cd3e8083fa54a5434ba738b71f7e83da41cf` |
| A · 1.3.17 | `a3569a49997ac9c8ac6212f3d44253fbb51ee455e9b0e2570dd3bf6948c22810` |
| B · 1.3.16 | `98830a59a2bf8ec107fc65168fe2bc5be1c7b521572b7caf44108c17db512fa0` |

## Evidence and scope

[Failure and automatic restart](</Volumes/Macintosh HD2/ZunoOS/build/f9-r1/arm64/fallback/boot.log>) · [Recovered desktop](</Volumes/Macintosh HD2/ZunoOS/build/f9-r1/arm64/fallback/inside.png>) · [Cold boot](</Volumes/Macintosh HD2/ZunoOS/build/f9-r1/arm64/cold/inside.png>) · [Archive test](</Volumes/Macintosh HD2/ZunoOS/build/f9-r1/arm64/extract-2/archive.txt>) · [Checkpoint records](</Volumes/Macintosh HD2/ZunoOS/build/f9-r1/arm64/audit-1/verified.json>)

The initial extraction harness expected the obsolete F6 completion marker, although the F8 helper returned success and the correct hashes. After correcting the marker check, a fresh child repeated the test through clean shutdown. Both runs are retained. The known Wine menu registration warning recurred. The ZunoOS launcher and archive operations succeeded. Automatic fsck again requested write access to read-only rescue media. F8 independently checked that same rescue image offline with e2fsck -fn and recorded exit code 0. No new kernel panic, OOM kill or filesystem error appeared in the two desktop tests.

This covers an unconfirmed desktop boot failure in QEMU. Earlier boot failures, other applications and physical ARM64 hardware remain outside this test. Physical ARM64 testing is pending.
