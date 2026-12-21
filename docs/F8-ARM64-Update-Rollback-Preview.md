# F8 · ARM64 Windows app persistence across an update and rollback

15 December 2026 · QEMU 11.1.2 HVF · 2 vCPUs · 1 GiB RAM · preview-1

Pre-signing rehearsal passed. The builder placed the reviewed 1.3.17 system image directly in inactive slot A on a disposable child of the original F7 disk. RAUC selected the other slot for each transition. This run does not qualify the signed desktop installer. Its verification is a separate step after offline signing.

## 7-Zip 26.06 x64

| Cold boot | Version and slot | Launch check | Checks passed |
|---|---|---:|---|
| baseline | 1.3.16 B | 6.92 s | ZIP test, extraction, hashes and GUI |
| updated | 1.3.17 A | 6.35 s | ZIP test, extraction, hashes and GUI |
| restored | 1.3.16 B | 6.33 s | ZIP test, extraction, hashes and GUI |
| normal | 1.3.16 B | 6.76 s | GUI only, standard boot |

The original 1.3.16 F7 development disk is an unsigned derivative. Its final ordinary boot supplied the existing runtime, registration and archive. The 1.3.17 candidate changes the system version and preview marker while retaining the F7 integration and exact F6 package. No runtime, application installer or replacement ZIP was attached. The application boots ran without a shared host directory. Each launch check includes UI detection and text recognition, and excludes boot time.

The first three app checks used temporary guest instrumentation and restored the boot configuration. They checked the mounted read-only runtime, registration and binary, ran 7-Zip's archive test and extracted journey.txt in a new directory under the application account. The graphical Windows process used Wine Wayland as UID 992. The ZIP was checked again after exit. All four app boots showed the existing icon and the expected ZIP path and member name in 7-Zip. The last ordinary cold boot used screenshots and guest events only. No OOM kill or kernel panic was observed.

## SHA-256 readbacks

| Artifact | SHA-256 |
|---|---|
| Optional FEX + Wine, 233.04 MiB | `99bcab9c465461ab9c6c7acf151308e93ad3efcea8c9ec26265f29b238ec3cba` |
| 7zFM.exe | `a12710799d5cb9b3076b86dd0f92d4a503b7062bc3efac62b7f4cb8a74e05931` |
| zuno.zip, 200 bytes | `0099e4efae0a9fa5e51e056b2952f97371a5935ddf1348e66ab9d5ee0ae68792` |
| journey.txt, 44 bytes | `f1441b5ef87fce781e2fe8763862cd3e8083fa54a5434ba738b71f7e83da41cf` |
| Update manifest | `03c381ec08570f64bfa1b1a9838b0f7b09e97acd27ec539e2b367bd37d0f7b40` |
| 1.3.17 A image, 411,320,320 bytes | `91ba33b5c96f645574366d6cff0436d06d991d657027d22c9ba9cf440f045d4b` |
| Original B partition, 1 GiB | `98830a59a2bf8ec107fc65168fe2bc5be1c7b521572b7caf44108c17db512fa0` |

The compressed system image is the same size as F7. Signed 1.3.16 rescue verified the verity tree and embedded root hash for the construction bundle. Its temporary construction signature is excluded from updater approval. The offline kit requests one ARM64 update signature. No signing keys are in the kit. A missing custody folder and mismatched request digest were refused in preflight.

The first harness launch returned early when it saw an unfinished JSON report. The verifier now publishes its completed report by rename. Wine menu registration errors appeared in guest logs, but the ZunoOS launcher and tested app actions succeeded. Scope covers a deliberate rollback, one Windows application and QEMU only. Automatic failed-boot recovery and physical ARM64 remain untested in F8. No public release was made.

[ARM64 evidence](</Volumes/Macintosh HD2/ZunoOS/build/f8-r1/preview-1/arm64/>) · [VM overlays](</Volumes/Seagate/ZunoOS-f8-r1/preview-1/arm64/>) · [Offline packet](</Volumes/Macintosh HD2/ZunoOS/build/f8-r1/Offline-Signing/>)
