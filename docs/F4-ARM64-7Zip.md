# F4 | Interrupted extraction, storage refusal and concurrent Windows apps

15 December 2026 · ARM64 QEMU with HVF · ZunoOS 1.3.16 Managed Alpha slot B

**Passed twice on independent boots with the final test scripts.**
Both retries on each boot recovered the full 256 MiB member. No tested
failure damaged an existing file. The input ZIP and all four extracted
copies matched their respective SHA-256 values. Notepad++ saved the
14-byte note during recovery and reopened it in a new process on both
boots. Both graphical applications were present in all 125 pressure samples.

| Measure | recovery-3 | recovery-4 |
|---|---:|---:|
| Bytes allocated at interruption | 6,258,688 | 6,258,688 |
| Retry after interruption, seconds | 3.83 | 5.50 |
| Retry on larger target, seconds | 3.91 | 5.64 |
| Pressure duration, seconds | 62.90 | 63.40 |
| Both GUI processes present | 61/61 | 64/64 |
| Samples also containing 7z.exe | 7 | 12 |
| Minimum available memory, MiB | 237.5 | 228.7 |
| Minimum free swap, MiB | 122.1 | 147.1 |
| Service peak through retry check, MiB | 387.5 | 393.4 |
| Sampled combined ZRAM pool peak, MiB | 46.6 | 43.5 |
| Reserve pool high-water mark, MiB | 16.39 | 15.79 |
| Available memory after exit, MiB | 789.0 | 785.9 |

Retry times include extraction, verification and publication. Memory
figures cover different scopes and should not be added. Each run recorded
21 disk reads of 320 MiB each, the single planned extractor kill, zero
out-of-memory kills, reserve release and clean shutdown. Neither guest
showed a kernel panic. Two runs establish repeatability for this workload
only.

## What was tested

Each run booted a new virtual disk on Seagate with two vCPUs and 1 GiB RAM.
The signed base used Linux 7.3.4-zuno-m12. The temporary FEX + Wine runtime,
F2 Wine server change and F3 ZRAM policy remain experimental. All three
Windows programs were checked as x86-64 PE files. 7-Zip 26.06 File Manager,
its command-line extractor and Notepad++ ran in the same restricted Wine
prefix as guest UID 992. The desktop was operated through QEMU keyboard input.
Notepad++ ran without plugins or session restoration.

- **Interrupted write.** The driver paused only the 7z.exe process after
  allocation began. The staged file already reported a 268,435,456-byte
  length. The driver verified its digest differed and confirmed that the
  publication check refused it. It then terminated the extractor, matched
  the signal to that PID, required status 137, and checked that the surviving
  wrapper removed the temporary file and directory. The retry used the
  original destination.
- **Insufficient space.** The normal path required the uncompressed size plus
  a 4 MiB margin. A dedicated 32 MiB guest tmpfs with 33,550,336 bytes
  available triggered refusal before launch. To exercise a write failure
  after admission, the test bypassed only the space check. 7-Zip reported
  “Disk full.” and exited with code 2. The test required no published file
  or residual staging directory. The retry selected a different destination
  with sufficient space. A pre-existing keep.txt had to survive both failure
  cases. A second attempt to write over the successful output was refused.
- **Concurrent applications.** While 7-Zip remained open, keyboard input
  replaced “draft” with “amber on cedar” in Notepad++. The test required
  the correct file hash during the retry sequence, after the extractions,
  and again after closing and relaunching the editor. It checked the
  visible text and confirmed that the 7-Zip file listing was unchanged.
- **Pressure.** A non-swappable tmpfs held 224 MiB of random data. A worker
  repeatedly read 320 MiB from the guest disk. The service used a 384 MiB
  soft limit and a 768 MiB hard limit. The temporary 256 MiB ZRAM reserve
  had a 64 MiB compressed pool cap, in addition to the primary 512 MiB
  logical device. Sampling began after the reserve decision. The pressure
  load ended before the editor restart. The reserve drained after app exit.

## Fixes and limits

The first development run (recovery-1) exposed unreadable scripts on the
host share. The runner now installs only the required scripts read-only
inside the guest. The worker also checks for early helper failure.
The next run (recovery-2) exposed the misleading preallocated length.
The revised test measures allocated blocks and checks actual content.
Both failed runs remain in the log set and are excluded from passing metrics.

The extraction helper uses a unique staging directory on the destination
filesystem. Its exit handler removes unpublished output. Successful files
pass size and digest checks before the same-filesystem hard link makes
them visible with no replacement. This prototype assumes a known ZIP
member, trusted SHA-256, a filesystem supporting hard links and a surviving
supervisor. Whole-VM power loss, arbitrary archives, separate Wine prefixes
and installer integration remain outside F4. Physical ARM64 testing is pending.

## Verification records

A cursor next to the final character produced an OCR error on the second
saved screenshot. The visible text was checked directly. The 101 × 15
pixel text strip excluding the cursor matched across all four saved and
reopened screenshots. The audit also requires the full reopened text
from OCR, plus the on-disk SHA-256 before and after the editor restart.

| Artifact | SHA-256 |
|---|---|
| Input ZIP | `f3eb3fda3622aab85ed41a23ad391f2fdc143f11fdb7e657c79227bbe1ee99e0` |
| Extracted member | `f37aa1755df2d21d2d2653ea350b23054631f3dddd55534e19423aa39aef04d1` |
| Notepad++ four.txt | `e48200e696efb610a5d847fb2020e364f3a39f175558c89ba06f6adb7d5c8b3e` |

Release verification checked the pinned CMS and index, inventory and ARM64
root. The parent slot B readback matched the signed 411,312,128-byte root
digest and the recorded 1 GiB partition digest. Disk checks on both
completed overlays found no allocations in slot B. This test changed no
signed image. The desktop installer still needs separate integration.

The HD2 evidence directory is `ZunoOS/build/f4-r1`. See metrics.csv,
parent-readback.json, the arm64 trial folders and prototype/scripts/f4/README.md.
The checksum manifest covers the HD2 files. The large payload and guest
disks remain under `ZunoOS-f4-r1` on Seagate.
