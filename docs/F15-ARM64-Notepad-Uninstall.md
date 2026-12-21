# F15 · Guided Notepad++ removal and reinstall

**Passed on the unsigned ARM64 development preview in QEMU.** Physical ARM64 testing remains pending. The F14 parent descends from signed 1.3.17. This build retains that version label, changes slot A and leaves slot B intact. It has no new release signature.

## User experience

In Apps, choose **Remove editor** beside Notepad++ 8.9.9.1. Both branches first switched to Delete and cancelled. Both icons stayed visible. Reopening the confirmation restored the Keep default. Confirming either choice removed only the editor icon, including after leaving Apps and returning. After a separate boot, double-clicking npp.exe in Files and confirming setup restored the launcher. Each branch then launched the editor from its icon, shut down and repeated the launch after a cold boot.

| Choice | After removal | After guided reinstall | After cold boot |
|---|---|---|---|
| [Keep saved data](</Volumes/Macintosh HD2/ZunoOS/build/f15-r1/arm64/keep-remove-1/selected.png>) | Executable gone, workspace and 19-byte note retained | [Original note](</Volumes/Macintosh HD2/ZunoOS/build/f15-r1/arm64/keep-reinstall-1/opened.png>) | [Original note](</Volumes/Macintosh HD2/ZunoOS/build/f15-r1/arm64/keep-cold-2/opened.png>) |
| [Delete saved data](</Volumes/Macintosh HD2/ZunoOS/build/f15-r1/arm64/delete-remove-1/selected.png>) | Entire editor workspace absent | [New empty note](</Volumes/Macintosh HD2/ZunoOS/build/f15-r1/arm64/delete-reinstall-1/opened.png>) | [Still empty](</Volumes/Macintosh HD2/ZunoOS/build/f15-r1/arm64/delete-cold-1/opened.png>) |

The original text was “zuno f14 saved note”. The Keep checks matched the F14 text pixels and file SHA-256. Delete removed the private workspace, including its preferences. Reinstall created a zero-byte note. The source executable remained in Files. This tests logical deletion. Earlier VM snapshots still contain the test data.

**Open document protection.** An additional guest requested deletion while the editor was running. The desktop [refused the request](</Volumes/Macintosh HD2/ZunoOS/build/f15-r1/arm64/live-guard-1/refusal.png>), kept both icons and [returned to the original document](</Volumes/Macintosh HD2/ZunoOS/build/f15-r1/arm64/live-guard-1/returned.png>).

## 7-Zip protection

The editor service marks the separate 7-Zip workspace read-only. The control service routes only fixed actions, rejects unknown actions and checks the resulting state. Keep removes the editor executable and preserves existing support files on reinstall. Delete targets only the fixed editor workspace. Both applications still share a Linux service account.

Read-only rescue compared the baseline and three checkpoints per choice using read-only disk attachments, read-only encrypted mappings and mounts without journal replay. The same **109 regular files** in the 7-Zip program and work folders matched by path and SHA-256 at every checkpoint. The FEX + Wine runtime and both installer files matched too. The 200-byte archive passed CRC validation and contained only the expected 44-byte journey.txt, checked byte for byte. 7-Zip 26.06 opened the original archive after both cold boots, showing [the member after Keep](</Volumes/Macintosh HD2/ZunoOS/build/f15-r1/arm64/keep-cold-2/inside.png>) and [the member after Delete](</Volumes/Macintosh HD2/ZunoOS/build/f15-r1/arm64/delete-cold-1/inside.png>). Both final system partition pairs matched the prepared roots.

## Measurements and checks

QEMU 11.1.2 with HVF, 2 vCPUs, 1 GiB RAM and separate Seagate overlays. All 12 controls tests passed. The selected desktop boots reached healthy slot A, logged in and powered down cleanly. No kernel panic, out-of-memory kill, filesystem error marker or FEX client setup failure appeared in those logs. The compressed preview root is 411,611,136 bytes (-4 KiB versus F14).

| Choice | Confirm to removal | Files search through reinstall | Cold boot launcher click to editor toolbar |
|---|---:|---:|---:|
| Keep | 1.66 s | 6.79 s | 12.54 s |
| Delete | 1.65 s | 46.45 s | 9.00 s |

These are single observations including automation overhead and variable host load. Delete required a fresh Wine workspace. The initial Keep cold capture showed the archive selected before its contents appeared. The test now waits for the exact archive path and member text pixels. Keep was repeated from the same reinstall image and all seven checkpoints were audited again. The first capture and audit remain available.

Wine logged RPC, disabled menu-builder and missing GnuTLS diagnostics. The rescue filesystem check reported status 8 when it could not open its read-only boot partition for automatic repair. The data comparisons completed. Network functions, arbitrary installers, secure erasure and signed upgrade behavior are outside this test.

## SHA-256 and evidence

| Item | SHA-256 |
|---|---|
| Preview root | 5a479d2b0d579327be1ed24723c891d1634ce1db9a0303f7bae179e89ede4070 |
| Notepad++ executable | 5518ad65f576b993c48da1878bda83a62f7a101d246aefab472379ca8800390c |
| Saved note | 92fb7534e1c9bbb7c41a9fb51e2367f364aad0a8fcebd9679c48422324b96553 |
| zuno.zip | dc08beea4ba1a499f8fda6409a6a8bde04695968d669df968cdc8efd3897a899 |
| journey.txt | f1441b5ef87fce781e2fe8763862cd3e8083fa54a5434ba738b71f7e83da41cf |

[Verification record](</Volumes/Macintosh HD2/ZunoOS/build/f15-r1/verified.json>) · [7-Zip inventory](</Volumes/Macintosh HD2/ZunoOS/build/f15-r1/arm64/audit-2/7zip-files.sha256>) · [Rescue evidence](</Volumes/Macintosh HD2/ZunoOS/build/f15-r1/arm64/audit-2/verified.json>) · [Build log](</Volumes/Macintosh HD2/ZunoOS/build/f15-r1/build-1/assembly.log>) · [Seagate overlays](</Volumes/Seagate/ZunoOS-f15-r1/arm64>)
