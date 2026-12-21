# F5 | Guided Windows installer on ARM64

15 December 2026 · ZunoOS 1.3.16 Managed Alpha · QEMU HVF · 2 vCPUs · 1 GiB RAM

## Verified results

**Pass for the ARM64 QEMU prototype with 7-Zip 26.06 x64.** The signed
1.3.16 base ran with temporary F5 components. The prototype is pending
release packaging. Physical ARM64 remains pending.

| Trial | Install check | Launch check | Uninstall result |
|---|---:|---:|---|
| keep-3 | 37.65 s | 7.41 s | Both workspace files identical |
| delete-2 | 36.87 s | 6.90 s | Workspace absent |
| keep-4 | 36.87 s | 6.86 s | Both workspace files identical |

The last two trials used the corrected status wait. All three had unique
boot IDs. The install interval starts at confirmation and includes desktop
and registration checks. Launch includes clicking the icon, verifying the
process, capturing the screen and reading the toolbar via OCR. These are
end-to-end test intervals, including the host checks.

The altered installer was refused and cancellation left no installation.
Each genuine install produced a clickable icon and a visible 7-Zip window.
The icon's blue area measured 943 matching pixels after installation and
zero before installation, immediately after removal and after revisiting
Apps. No residual app process or OOM kill was observed. All three guests
shut down cleanly. All nine Rust controls tests passed.

Each installed Wine prefix occupied 108,944 KiB (106.4 MiB) with 676
system files shared. Systemd reported service memory peaks up to 389.9M
and swap peaks up to 436.6M across the three runs. These are separate
peaks, measured with ZRAM enabled. The swap demand merits another check
before recommending this workflow for low-memory hardware.

## Disk integrity and evidence

QEMU 11.1.2 ran the ARM64 guest on HVF with Linux 7.3.4-zuno-m12.
The runner verified the release index CMS and inventory. The frozen
parent and all three completed children passed qemu-img check. None of
the children allocated blocks over slot B. The signed root bytes read
back from the parent matched the inventory. The full 1 GiB slot B
partition also matched the reference.

- Root SHA-256 `e46cf28163bd819f5f4cf32c6df3549ae02502950430e37323209869d4d77ca3`
- Slot B SHA-256 `eef45980d5168d2cc976de6a1c9d066f04a89c4bb677dfff5d66b9dfcc8e5b67`

The evidence directory on Macintosh HD2 is `ZunoOS/build/f5-r1`.
See [metrics](../build/f5-r1/metrics.csv), [disk readback](../build/f5-r1/parent-readback.json),
[build log](../build/f5-r1/compiled-2/build.log), [installer](../build/f5-r1/arm64/keep-4/review.png),
[launcher](../build/f5-r1/arm64/keep-4/launcher.png), [running app](../build/f5-r1/arm64/keep-4/opened0.png)
and [removal](../build/f5-r1/arm64/delete-2/remove.png). The prototype directory includes
the changed sources and test instructions. Guest disks and test payloads
are on Seagate under `ZunoOS-f5-r1`.

## User workflow

Open Files and double-click the supported 7-Zip 26.06 x64 installer.
Review the version, choose Install, then Show in Apps. Click the blue
7z icon to open the file manager. Close it and choose Remove 7-Zip.
The default keeps the workspace. Selecting deletion removes that workspace.

## Integration

The guest used the FEX 2612.1 and Wine 10.0 test runtime. The Windows
runtime pack occupies 218.4 MiB (229,003,264 bytes). Setup also reads
a separate reference filesystem to extract libraries. The per-user
prefix size in the results table excludes these shared assets. Uninstall removes
the application and handles the workspace choice. The base Wine
environment remains available for reuse.

The C++ shell enables the Windows actions when the ARM64 runtime is
ready at session startup. The ARM64 shortcut opens Files. The Rust
broker requires the runtime, rejects direct install requests and routes
the guided request to the Windows service. The service checks the live
desktop session and uses a dedicated non-login account, UID 992, with
private networking, a read-only system and a separate writable workspace.
The service memory thresholds are 384 MiB soft and 768 MiB hard.

Files checks the installer at review and confirmation. The worker checks
its own copy, initializes the x64 Wine environment under FEX, shares
identical system files and runs the silent installer. It verifies the
installed application before writing the registration marker. The
launcher checks both the registration and executable. No Windows VM,
Windows installation or user configuration of Wine was used.

## Acceptance checks

Each final trial started from an independent child of the clean slot B
fixture on Seagate. The pre-login test setup checked for an absent prefix,
added the application service and test binaries in temporary mounts, and
placed the real installer and a copy modified at byte offset 200 in Files.
The QA console handled staging and filesystem checks. QEMU pointer and
keyboard input drove review, cancellation, installation, launch, closing,
removal and shutdown.

- Verify the icon is absent. Double-click the altered installer and require
  refusal. Double-click the genuine file and cancel. Require no staged file,
  installation marker or installed executable after either action.
- Double-click again and confirm. Check the copied installer, installed file
  hash, cleaned staging paths and absence of the Wine Z drive mapping.
- Check the icon using the launcher image. Click it, require a 7zFM.exe
  process with UID 992 and the Wine Wayland driver, then verify the
  Extract and Test toolbar labels in the captured window.
- Close the window and wait for the service to go inactive. Add a text
  fixture to the app workspace. Remove through Apps, then revisit Apps.
  Require no icon, registration or executable. Compare both files for
  Keep, or require the workspace directory to be absent for Delete.
  Check no leftover app processes, no OOM kill and a clean power down.

| File | SHA-256 |
|---|---|
| 7z2606-x64.exe | `9b697f65ecc2d9b0152f5ee96d72dde522a7827690349d9307935dacf40f42ec` |
| 7zFM.exe | `a12710799d5cb9b3076b86dd0f92d4a503b7062bc3efac62b7f4cb8a74e05931` |
| welcome.txt | `322f1f080f1962ca3da4ff6487fcfe6aac9ad0283d3bc2734100fe801e7686a2` |
| keep-me.txt | `9d4e9177d3528a3bd5c0e1e1101093c0882d699537d72199e6347415f28eed17` |

## Issues corrected

- The ARM64 shell and broker originally blocked this path. Both now
  recognize the optional runtime. The x86-64 implementation retains its
  existing native Wine path. This cycle tested ARM64 only.
- The host runner now creates its Seagate staging directory before invoking
  the release verifier. In keep-1 systemd could not resolve the app user.
  The guest now provisions the missing dedicated account for this test.
  The runner detects a skipped service early.
- In keep-2 the app workflow completed but the test waited for a Home
  event that Escape did not generate. The runner now uses the Home dock
  icon. The revised launcher separates the editor heading from the native
  app buttons and fixes clipped text. The pilot logs are retained separately.
- In delete-1 the service exited successfully between two status reads.
  The old test treated this as an error. The corrected runner waits for
  the desktop to confirm installation, then checks the registration and
  service result. All three incomplete attempts are excluded from pass
  counts. All completed trials used the same second build of the shell
  and broker.

## Scope

Only the pinned installer was qualified. This test does not qualify
other Windows apps, 32-bit executables, networking, long-running workloads
or reboot persistence. The Wine logs include OLE/RPC startup errors and
messages about missing 32-bit and disabled menu components. The tested
7-Zip workflow completed despite those messages. Physical ARM64 remains
pending.

The guest used a temporary development overlay. The signed package
remains unchanged. The release still needs packaging of the runtime,
account and service, signing, and a separate clean-install and reboot
check. Do not distribute the QA runtime or its console as a release.
