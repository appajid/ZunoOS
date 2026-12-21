# F14 · Notepad++ and 7-Zip on ARM64

16 December 2026 · QEMU 11.1.2 with HVF · 2 vCPUs · 1 GiB per guest

**Passed on the unsigned development preview.** Files installed Notepad++ 8.9.9.1 x64 from the approved portable executable. Both launcher icons worked. Notepad++ reopened its saved line after power-off. 7-Zip 26.06 x64 opened the original archive while the editor was running.

## What was verified

| Check | Evidence |
|---|---|
| Baseline | F13 Keep Data disk, existing runtime and 7-Zip archive verified before setup. The editor workspace was absent. |
| Refusal | A same-size executable with its first byte changed was [refused by Files](</Volumes/Macintosh HD2/ZunoOS/build/f14-r1/arm64/install-4/refusal.png>). The log contains one confirmation for the approved copy. |
| Guided install | Double-click in Files, [review](</Volumes/Macintosh HD2/ZunoOS/build/f14-r1/arm64/install-4/installer-review.png>), install, then [Show in Apps](</Volumes/Macintosh HD2/ZunoOS/build/f14-r1/arm64/install-4/launcher.png>). The worker independently verified its staged copy and checked the installed file on launch. |
| Save | Launched via the new icon, typed “zuno f14 saved note” and [saved with Ctrl+S](</Volumes/Macintosh HD2/ZunoOS/build/f14-r1/arm64/save-4/saved.png>). |
| Cold boot | New QEMU process and ordinary login. The [reopened line](</Volumes/Macintosh HD2/ZunoOS/build/f14-r1/arm64/cold-4/opened.png>) matched the original text region pixel for pixel, excluding the blinking caret. |
| Concurrent use | A separate diagnostic boot from the saved disk recorded [both processes](</Volumes/Macintosh HD2/ZunoOS/build/f14-r1/arm64/check-2/processes.txt>), [journey.txt inside zuno.zip](</Volumes/Macintosh HD2/ZunoOS/build/f14-r1/arm64/check-2/inside.png>) and the [editor after closing 7-Zip](</Volumes/Macintosh HD2/ZunoOS/build/f14-r1/arm64/check-2/editor-back.png>). The boot configuration was restored before testing. |
| Reverse order | A separate ordinary boot opened the ZIP first. The editor [reopened the saved line](</Volumes/Macintosh HD2/ZunoOS/build/f14-r1/arm64/cold-7/opened.png>) and [7-Zip remained open](</Volumes/Macintosh HD2/ZunoOS/build/f14-r1/arm64/cold-7/zip-back.png>) after closing the editor. |
| Identity | [Guest file hashes](</Volumes/Macintosh HD2/ZunoOS/build/f14-r1/arm64/check-2/files.txt>) matched the expected 19-byte text, original archive and both Windows binaries. The diagnostic guest reported zero OOM kills. |

## Cost

During the diagnostic run, the guest reported 154.5 MiB available with both apps open. The editor process showed 126.8 MiB resident and the file manager 74.4 MiB. This is a single sample. The figures include shared pages and exclude helper processes.

The compressed system image grew by 288 KiB. The user supplies the 8.20 MiB executable separately. The editor’s own Wine workspace occupied 110.9 MiB on disk after saving. Both apps reused the existing optional runtime. Setup linked 676 matching Wine files to read-only originals.

The guided install took 40.68 s from Files navigation through returning to Apps. The first measured editor launch took 8.89 s and the ordinary cold-boot relaunch took 8.85 s. With 7-Zip open first, the editor took 19.76 s. With the editor open first, 7-Zip took 6.91 s. These are individual observations including screenshot detection, excluding OS boot. Two more guests repeated the 7-Zip-first workflow concurrently. Both reopened the correct note and returned to the original ZIP. Their editor launch times were 26.27 s and 15.79 s. [Parallel checks](</Volumes/Macintosh HD2/ZunoOS/build/f14-r1/parallel.json>)

## Boundaries

Build 3 was derived from signed 1.3.17 slot A. Its changed root is unsigned and retains the inherited version label. The signed parent and original slot B are unchanged. No update, release or physical ARM64 qualification is claimed. The test covered one hash-pinned portable executable and a local note in the editor workspace. General installers, editor uninstall, upgrades, network features and native file sharing remain untested here. The apps use separate Wine workspaces. Both services run as UID 992 without effective Linux capabilities. The Administrator label in Wine refers to the emulated Windows environment. Both apps share a Linux account.

## Issues and fixes

The first build displayed obsolete drive D guidance. Build 2 points to the actual workspace. The first negative-control run stalled because the test retained the Files search. The repeated run cleared the filter and started from the same prepared disk.

In build 2, opening 7-Zip second produced an FEX server connection failure. The editor now uses a private HOME, XDG data and XDG configuration in its own Wine workspace. A diagnostic override first demonstrated the fix. Build 3 included it directly, and the verification guest checked the installed script digest and absence of the override. The exact internal lock mechanism was not examined.

In the first reverse-order run the editor remained visible after the close shortcut. A second attempt under concurrent guest load timed out with a partially painted editor after 12 screenshot polls. The test now allows up to 45 polls for a complete toolbar, focuses the editor before closing it and waits for the window to clear. The first successful reverse-order retry ran alone. Startup time under concurrent guest load remains variable.

Wine logged setup, RPC, disabled menu-builder and missing GnuTLS diagnostics. Rescue logged its read-only automatic filesystem check warning. None blocked the local file checks.

## SHA-256

| Artifact | Digest |
|---|---|
| Preview root | `66e29b4333abea4dc3e3e807ebcf94306a9103626a37fe2380f8d3e3b588ded0` |
| Editor executable | `5518ad65f576b993c48da1878bda83a62f7a101d246aefab472379ca8800390c` |
| Saved note | `92fb7534e1c9bbb7c41a9fb51e2367f364aad0a8fcebd9679c48422324b96553` |
| Original zuno.zip | `dc08beea4ba1a499f8fda6409a6a8bde04695968d669df968cdc8efd3897a899` |

[Build and baseline](</Volumes/Macintosh HD2/ZunoOS/build/f14-r1/build-3-preflight.json>) · [Verified checkpoints](</Volumes/Macintosh HD2/ZunoOS/build/f14-r1/verified.json>) · [Test disks](</Volumes/Seagate/ZunoOS-f14-r1/arm64>)
