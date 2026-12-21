# F6 · Optional FEX + Wine runtime on ARM64

15 December 2026 · ZunoOS 1.3.16 development derivative · QEMU 11.1.2
HVF · 2 vCPUs · 1 GiB guest RAM · 4 KiB pages · Linux 7.3.4-zuno-m12

**Passed the 7-Zip 26.06 x64 workflow across three post-install cold boots.**
The desktop started from local storage with the package and installer media
detached. The application icon, window, ZIP path and member were present
after each power cycle. The first two cold boots also verified the archive
and extracted file byte for byte. Physical ARM64 testing remains pending.

## Package and system integration

The read-only [optional package](</Volumes/Seagate/ZunoOS-f6-r1/build-1/artifacts/zuno-fex-wine-1-arm64.squashfs>)
is 244,355,072 bytes (233.04 MiB). It packages FEX 2612.1, Wine 10.0,
the selected x86-64 support libraries, the bounded Wine server, worker,
shared-file helper and ZRAM module. The separate 403 MiB reference
filesystem from F5 is only needed at build time. The desktop includes
the F5 shell and broker, a dedicated non-login user, the startup service,
a privileged importer and the expected size and SHA-256 of the optional
pack. The compressed development system image is 411,316,224 bytes,
4,096 bytes larger than its signed source. The Windows installer is
separate. No Windows installation was used.

Import is an explicit administrative step in this development build.
It copies to a temporary file on persistent storage, checks it, then
renames it atomically. Activation verifies the pin on each boot and
mounts the package read-only before starting the desktop. Wine runs
on demand as UID 992 with a private network and dedicated workspace.
The profile used 512 MiB ZRAM. The 7-Zip prefix initially used 108,944 KiB
(106.39 MiB), with 676 shared system files. Systemd reported a peak of
387.1M memory and 352.4M swap during installation. The two instrumented
cold launches peaked at 388.3M memory and 245.1M swap or less. These
are per-service peaks, measured separately. No OOM kill was observed.

## Results

| Boot | Verified action | Launch check |
|---|---|---:|
| import-1 | Desktop usable without the package, icon absent, offline package and installer imported | — |
| install-1 | Double-click in Files, confirm, show in Apps, save ZIP, open from launcher | 7.91 s |
| cold-1 | Registered app, ZIP test and fresh extraction, GUI reopen | 6.32 s |
| cold-2 | Same checks in another guest, different extraction directory, boot configuration restored | 6.32 s |
| cold-3 | Ordinary login without QA console, click launcher, open ZIP and view member | 6.92 s |

The guest reported 35.13 s from Install confirmation to the desktop
success message. The entire guided test from opening Files through
returning to Apps took 41.37 s. Launch timings include keyboard or
pointer input, screen capture and OCR. The instrumented runs used the
7-Zip command line before GUI launch. Only cold-3 launched directly
after login without these preceding operations.

Each boot used a new QEMU process and a new disk child of the preceding
powered-off guest. No VM memory snapshot or host filesystem share was
used. Only import-1 received the optional package and installer devices
in the successful chain. The ZIP was created by the installed Windows
7z.exe under the app account. The test deleted the original 44-byte
journey.txt before verifying recovery. The first two cold boots ran
7-Zip test and extraction to independent destinations. All launch
screens were checked against the original window title and member
name. Cold-3 provides visual evidence only for the archive contents.

| Item | SHA-256 |
|---|---|
| Runtime package | `99bcab9c465461ab9c6c7acf151308e93ad3efcea8c9ec26265f29b238ec3cba` |
| Installed 7zFM.exe | `a12710799d5cb9b3076b86dd0f92d4a503b7062bc3efac62b7f4cb8a74e05931` |
| zuno.zip (200 bytes) | `a562cfc67f3bd06f6781b32be9d6a6352a39b035725a383998e1a6bb06edadad` |
| journey.txt | `f1441b5ef87fce781e2fe8763862cd3e8083fa54a5434ba738b71f7e83da41cf` |

## Failure handling

Two additional independent boots tested a copy with one byte changed
and its original size preserved. The importer returned status 65
and left no staged or installed runtime. A disposable guest then
received that damaged copy as a simulated storage fault. On a normal
boot the service refused to mount it. Login and Apps still worked,
Windows actions were unavailable and the launcher showed no 7-Zip
icon. Both guests shut down normally. The original package retained
its digest.

## Scope and evidence

The original 1.3.16 release index, signature and source root were
verified. The F6 image is a separate **unsigned development build**.
The preview root matched independent slot B readback. All five main
disk children passed structural checks and inherited the preview
system partition without writes. No release or production keys were
changed. The matching size and SHA-256 checks rely on a pin in the
development root. A signed release still needs its own qualification.

Wine logged OLE/RPC errors, missing 32-bit and GnuTLS components and
a disabled menu helper. The observed offline 64-bit 7-Zip tasks passed.
Other Windows software, network services, 32-bit support, low-memory
systems, signed updates and physical devices were outside this gate.

The [evidence folder](</Volumes/Macintosh HD2/ZunoOS/build/f6-r1>) contains
the [metrics](</Volumes/Macintosh HD2/ZunoOS/build/f6-r1/metrics.csv>),
[readback](</Volumes/Macintosh HD2/ZunoOS/build/f6-r1/build-1/readback.json>),
[launcher](</Volumes/Macintosh HD2/ZunoOS/build/f6-r1/arm64/cold-3/launcher.png>),
[ordinary boot screenshot](</Volumes/Macintosh HD2/ZunoOS/build/f6-r1/arm64/cold-3/inside.png>),
serial logs, test sources and checksums. Seagate holds the virtual
disks and package. Keep the QCOW backing files in their original locations.
