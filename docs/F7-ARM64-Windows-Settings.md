# F7 · Optional Windows support in System Settings

15 December 2026 · ARM64 QEMU 11.1.2 with HVF · 2 vCPUs · 1 GiB RAM · ZunoOS 1.3.16 + F7 preview

**Passed in QEMU.** Removing and reinstalling FEX + Wine preserved the registered copy of 7-Zip 26.06 x64, its ZIP and the text inside. The existing icon returned after restart. Physical ARM64 testing remains pending.

## How to use it

1. Attach the approved read-only Windows support package to the VM. Open **System Settings → Windows apps** by clicking the card or pressing **W**.
2. Select **Install support**, confirm, then restart. The package can now be detached. Windows apps launch on demand.
3. To remove support, close Windows apps, choose **Remove support**, confirm and restart. Reattach the package and repeat step 2 to enable the installed apps again.

The wrapper checks for a single read-only support device with serial `zuno-fex-runtime`. The existing F6 importer checks size and SHA-256 before replacing the persistent package atomically. Settings opens the desktop confirmation panel. Only the controls broker can request the two fixed service actions for the active session. It checks the current state and pending 7-Zip work. Removal withdraws the ready marker immediately and unlinks only the runtime file. Restart releases its read-only mounts. This keeps the Windows workspace and app registration intact.

## Seven cold boots on one disk lineage

Each row used a fresh QEMU process with a child disk backed by the previous powered-off disk. The test used keyboard and mouse input in the desktop. The first boot staged the approved 7-Zip installer in Files. The first six used instrumentation for checks and archive operations. Each Settings change included a cancellation check before confirmation.

| Evidence folder under arm64 | Verified behavior | Elapsed |
|---|---|---:|
| import-1 | Opened the panel with W, cancelled, then installed and verified the optional package | 2.94 s |
| install-1 | Booted with media detached. Double-clicked the installer in Files, confirmed, launched from Apps and viewed the new ZIP | 6.32 s launch check |
| remove-1 | Cancelled, then removed support. Icon disappeared immediately. App and ZIP still matched | 0.90 s |
| absent-1 | Support remained off after restart. Installation without media failed and preserved both files | 0.65 s |
| reinstall-1 | Used the pointer in maximized Settings to reinstall from the support volume alone. Verified the local package hash | 3.46 s |
| restore-1 | With media detached, 7-Zip tested and extracted the same ZIP. The restored icon opened the original app and archive | 6.28 s launch check |
| normal-1 | Cold boot without QA console or attached package. The icon opened the archive and showed journey.txt again | 6.74 s launch check |

Settings times measure confirmation through the returned panel state. Launch checks include window detection and text recognition. On instrumented boots they include checking the application user and Wine Wayland driver. Boot and restart time are excluded.

The separate **7-Zip application install** took 151.38 s from confirmation to the installed event during concurrent disk readback. Repeating it on a fresh child of import-1 without the readback took 35.11 s (install-quiet). The corresponding end-to-end automated installer workflows took 157.28 s and 41.20 s. Both passed. The difference warrants keeping disk verification separate from measurements. Two observations cannot isolate the cause. The timing repeat generated a new ZIP and was excluded from the persistence comparison.

## Saved data and evidence

The installed x64 7z.exe created `C:\work\zuno.zip` from a 44-byte file. The source was removed. The test compared ZIP and app hashes before and after each change and checked the extracted bytes on restore. On the final ordinary boot, screenshot matching verified the ZIP path and member name visually. The final boot had no in-guest hash probe.

| Item | SHA-256 |
|---|---|
| zuno.zip | `0099e4efae0a9fa5e51e056b2952f97371a5935ddf1348e66ab9d5ee0ae68792` |
| journey.txt | `f1441b5ef87fce781e2fe8763862cd3e8083fa54a5434ba738b71f7e83da41cf` |
| 7zFM.exe | `a12710799d5cb9b3076b86dd0f92d4a503b7062bc3efac62b7f4cb8a74e05931` |
| F6 runtime | `99bcab9c465461ab9c6c7acf151308e93ad3efcea8c9ec26265f29b238ec3cba` |
| F7 compressed system image | `eddd0ada9fdcc160b04213318ef052bb4933bfd8e34038d8b6e99baeef81a3cc` |

## Footprint and limits

The compressed preview is 411,320,320 bytes, up 4 KiB from F6. The unchanged 233.04 MiB optional package contains FEX 2612.1 and Wine 10.0. The app environment measured 108,944 KiB initially and 108,952 KiB after recovery. The two instrumented launches recorded zero OOM kills. No Windows installation was used.

The build passed 11 Rust tests. Independent checks validated the signed 1.3.16 source and compared the F6 and F7 disk contents against their separate artifacts. The lifecycle audit checked disk hashes, ancestry, qcow2 integrity, absence of new slot B writes, guest health, powerdown and UI evidence. This is an **unsigned local development preview**. The signed release remains unchanged. The tested path requires a VM operator to attach the package. Only 7-Zip x64 was exercised. Wine RPC and menu registration errors and accessibility bus messages remain in the logs. No broader app compatibility or screen-reader result is implied.

[HD2 evidence](</Volumes/Macintosh HD2/ZunoOS/build/f7-r1/>) includes metrics.csv, build-1/readback.json, guest logs, screenshots, frozen input hashes and selected sources. [Seagate disks](</Volumes/Seagate/ZunoOS-f7-r1/>) depend on the retained F6 and 1.3.16 parent images. See scripts/f7/README.md in the project for reproduction with the existing build and test infrastructure.

