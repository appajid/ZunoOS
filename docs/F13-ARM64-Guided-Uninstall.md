# F13 · Guided 7-Zip uninstall and reinstallation

16 December 2026 · Signed ZunoOS 1.3.17 slot A · ARM64 QEMU 11.1.2 HVF · 2 vCPUs and 1 GiB per VM

**Passed.** Keep saved data preserved the original ZIP across uninstall, reinstallation and a cold boot. Delete saved data removed the workspace. Reinstalling recreated only the default welcome file. Both launcher icons disappeared during removal, returned after reinstall and launched 7-Zip 26.06 x64 after a cold boot.

## Desktop results

| Check | Keep saved data | Delete saved data |
|---|---|---|
| Cancel a pending deletion | App still registered, default returned to Keep | App still registered, default returned to Keep |
| Confirmed removal | [Keep selected](</Volumes/Macintosh HD2/ZunoOS/build/f13-r1/arm64/keep-remove-1/selected.png>) | [Delete selected](</Volumes/Macintosh HD2/ZunoOS/build/f13-r1/arm64/delete-remove-1/selected.png>) |
| Icon after refresh and reboot | Absent | Absent |
| Data immediately after removal | Original ZIP and welcome file | Workspace absent |
| Double-click reinstall through Files | [Launcher restored](</Volumes/Macintosh HD2/ZunoOS/build/f13-r1/arm64/keep-reinstall-1/restored.png>) | [Launcher restored](</Volumes/Macintosh HD2/ZunoOS/build/f13-r1/arm64/delete-reinstall-1/restored.png>) |
| Cold start after reinstall | [Original journey.txt in zuno.zip](</Volumes/Macintosh HD2/ZunoOS/build/f13-r1/arm64/keep-cold-1/inside.png>) | [Only welcome.txt](</Volumes/Macintosh HD2/ZunoOS/build/f13-r1/arm64/delete-cold-1/workspace.png>) |
| Windows 7-Zip operations | [Original ZIP tested and extracted](</Volumes/Macintosh HD2/ZunoOS/build/f13-r1/arm64/keep-archive-2/archive.txt>) | [New ZIP created, tested and extracted](</Volumes/Macintosh HD2/ZunoOS/build/f13-r1/arm64/delete-archive-2/archive.txt>) |

Each branch started from the same frozen F12 cold disk on Seagate. The host rechecked the F12 inventory, signed update and backing chain. Both branches used isolated copies. The original disk remained read-only. There was no manual removal of application files or adjustment of saved data during the six ordinary desktop boots.

The first session selected Delete and cancelled. The next review reset to Keep. The test confirmed the intended option and refreshed Apps. After shutdown, a new QEMU process checked that the icon was still absent. Files opened the original installer by double-click, and the new icon launched 7-Zip. A third ordinary start checked the launcher and workspace again. All six sessions confirmed A and shut down cleanly without an attached runtime package, file share or debug console.

## File verification

Read-only rescue inspection covered the baseline and all three checkpoints per branch. Both removals cleared the installed marker, 7z.exe and 7zFM.exe. Both reinstalls restored the expected 7zFM.exe digest. FEX + Wine and the installer in Files remained unchanged at every checkpoint. Both final A and B partitions matched F12.

The retained 200-byte archive passed CRC checks. Its only member matched the original 44 bytes. A separate instrumented child of each final disk ran Windows 7z.exe. The Keep child extracted the original journey.txt. The Delete child verified that only welcome.txt remained and created post-delete.zip from it. Extraction matched that new input byte for byte. The tests establish logical file removal in the guest. The original test data remains in the preserved baseline and snapshots.

| Item | SHA-256 |
|---|---|
| FEX + Wine | `99bcab9c465461ab9c6c7acf151308e93ad3efcea8c9ec26265f29b238ec3cba` |
| Installer in Files | `9b697f65ecc2d9b0152f5ee96d72dde522a7827690349d9307935dacf40f42ec` |
| Reinstalled 7zFM.exe | `a12710799d5cb9b3076b86dd0f92d4a503b7062bc3efac62b7f4cb8a74e05931` |
| Retained zuno.zip | `dc08beea4ba1a499f8fda6409a6a8bde04695968d669df968cdc8efd3897a899` |
| Original journey.txt | `f1441b5ef87fce781e2fe8763862cd3e8083fa54a5434ba738b71f7e83da41cf` |
| New post-delete.zip | `add611c0dbcc1f3f5781061f86039119fb04cf80065278a0c96f5c173a3b7cbe` |

## Timing and scope

| Operation | Keep | Delete |
|---|---|---|
| Removal confirmation to completion | 7.75 s | 7.74 s |
| Files search through guided install | 13.05 s | 13.01 s |
| First launch after reinstall | 6.71 s | 6.71 s |
| Launch after cold boot | 6.73 s | 6.72 s |

The two branches ran concurrently. Times are single observations and include UI detection. Launch times exclude OS boot. The test covers 7-Zip’s Windows workspace. It does not establish how another app handles saved data.

The first two archive checks returned successful service exit codes, but terminal control sequences interrupted the words used by the host checker. The test helper now captures plain text before forwarding it. The original attempts are retained for diagnosis. Fresh children repeated both checks with the same success and hash requirements.

The known Wine menu-builder warning, firmware messages and systemd bpf-restrict-fs load warning recurred. No ordinary desktop boot showed a kernel panic, fallback or OOM kill. Automatic fsck requested write access to read-only rescue media and returned 8. The independent F8 read-only check for the same rescue image recorded 0. Signed system files are unchanged. Physical ARM64 testing remains pending.

[Checkpoint hashes](</Volumes/Macintosh HD2/ZunoOS/build/f13-r1/arm64/audit-1/verified.json>) · [Source identity](</Volumes/Macintosh HD2/ZunoOS/build/f13-r1/arm64/source.json>) · [Private QEMU disks](</Volumes/Seagate/ZunoOS-f13-r1/arm64>)
