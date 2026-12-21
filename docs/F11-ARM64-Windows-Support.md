# F11 · Windows support after a signed 1.3.17 retry

16 December 2026 · ARM64 QEMU 11.1.2 · HVF · 2 vCPUs · 1 GiB RAM

**Passed.** Removing the optional runtime hid the 7-Zip launcher. System Settings refused both a missing package and a damaged copy. Reinstalling the approved FEX + Wine package and restarting without media restored the original icon. The installed 7-Zip 26.06 x64 opened its saved ZIP, tested it and extracted the original file. Only the runtime was reinstalled.

## Desktop checks

Each row used a new VM process and a child of the previous powered-off disk. The starting point was the last F10 cold boot on confirmed 1.3.17 A. All five ordinary sessions confirmed A and shut down cleanly. Each Settings operation was first cancelled and then confirmed. No guest debug console or host directory share was attached for these steps.

| Step | Result | Seconds | Screenshot |
|---|---|---:|---|
| Remove support | Launcher hidden immediately | 0.64 | [View](</Volumes/Macintosh HD2/ZunoOS/build/f11-r1/arm64/remove-1/after.png>) |
| Restart, install without media | Required a package | 0.65 | [View](</Volumes/Macintosh HD2/ZunoOS/build/f11-r1/arm64/missing-1/result.png>) |
| Try a same-size damaged package | Import refused | 3.44 | [View](</Volumes/Macintosh HD2/ZunoOS/build/f11-r1/arm64/damaged-1/result.png>) |
| Install approved package | Staged for next start | 5.20 | [View](</Volumes/Macintosh HD2/ZunoOS/build/f11-r1/arm64/install-1/result.png>) |
| Restart without media | 7-Zip opened zuno.zip and showed journey.txt | 6.75 | [View](</Volumes/Macintosh HD2/ZunoOS/build/f11-r1/arm64/restored-1/inside.png>) |

Settings timings use the host clock from clicking confirm until the guest status event arrives. Launch timing includes screen recognition. All exclude boot time. The package is 244,355,072 bytes. No 7-Zip installer was supplied.

## Persistence

Read-only rescue inspection checked the five encrypted checkpoints. Each retained the app registration, the exact Windows executable, the original 200-byte ZIP, its CRC and its only member. The runtime file was absent after removal and both refusals. The approved runtime matched its original hash at staging and after restart. No temporary import file remained. The final full A and B partitions matched the F10 references.

| Item | SHA-256 |
|---|---|
| FEX + Wine | `99bcab9c465461ab9c6c7acf151308e93ad3efcea8c9ec26265f29b238ec3cba` |
| Damaged package refused | `66e48cacb264286d6167f186a42915c7375ec51559538045d75237c83c22f590` |
| 7zFM.exe | `a12710799d5cb9b3076b86dd0f92d4a503b7062bc3efac62b7f4cb8a74e05931` |
| zuno.zip | `0099e4efae0a9fa5e51e056b2952f97371a5935ddf1348e66ab9d5ee0ae68792` |
| journey.txt · 44 bytes | `f1441b5ef87fce781e2fe8763862cd3e8083fa54a5434ba738b71f7e83da41cf` |

A separate instrumented child of the restored disk ran the installed Windows 7z.exe through FEX and Wine. Both the archive test and extraction succeeded. SHA-256 of the extracted file matched F10.

## Observations and limits

Settings gives the same generic message for missing and damaged media. The service log distinguishes `ZUNO_F7_MEDIA_REQUIRED` from `ZUNO_FEX_IMPORT_REFUSED`. A future build should tell users when to attach a package and when to replace it. The signed system remained unchanged.

Wine diagnostics from this run were restored (`winemenubuilder.exe -a -r`), extraction (`winemenubuilder.exe -a -r`). The application checks succeeded. The five ordinary boots repeated F10’s early firmware image errors and systemd bpf-restrict-fs load warning. Each proceeded to a confirmed desktop. This test does not establish filesystem isolation. QEMU also warns that the monitor command-line syntax is deprecated. Automatic fsck on read-only rescue media returned status 8. F8’s independent read-only check of that same rescue image returned 0.

This test covers the F10 ARM64 QEMU disk lineage and 7-Zip. It does not qualify a fresh installation, other Windows apps or physical ARM64 hardware. Physical ARM64 testing remains pending.

[Checkpoint hashes](</Volumes/Macintosh HD2/ZunoOS/build/f11-r1/arm64/audit-1/verified.json>) · [Windows extraction](</Volumes/Macintosh HD2/ZunoOS/build/f11-r1/arm64/extract-1/archive.txt>) · [Private disk chain](</Volumes/Seagate/ZunoOS-f11-r1/arm64>) · [Input identities](</Volumes/Macintosh HD2/ZunoOS/build/f11-r1/arm64/source.json>)
