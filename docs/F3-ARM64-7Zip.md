# F3 | Single-file extraction with Windows 7-Zip on ARM64

15 December 2026 · ZunoOS 1.3.16 Managed Alpha, slot B · QEMU only

**Passed on three consecutive fresh boots with automatic ZRAM.** Windows
7-Zip extracted the 256 MiB file without splitting it and recovered the
same bytes from the rebuilt archive on each boot. All nine Files saves and
reopens matched. No guest reported an out-of-memory kill, forced 7-Zip exit
or kernel panic. Physical ARM64 testing remains pending.

## Observed results

| Trial | First extract, s | Second extract, s | Round trip, s | Lowest free swap, KiB | Reserve peak, MiB | Total ZRAM pool peak, MiB | Service peak, MiB |
|---|---:|---:|---:|---:|---:|---:|---:|
| Fixed control | 6.32 | 5.26 | 23.93 | 8 | — | 30.5 | 387.3 |
| Auto 1 | 6.53 | 3.46 | 21.59 | 240,152 | 3.87 | 30.4 | 388.4 |
| Auto 2 | 5.62 | 4.63 | 19.94 | 169,464 | 10.60 | 39.9 | 391.0 |
| Auto 3 | 3.75 | 3.25 | 17.06 | 266,008 | 0.02 | 29.6 | 387.3 |

| Trial | Load, s | Minimum available RAM, MiB | Available after exit, MiB | Slowest save, s | Slowest reopen, s | Settings Tab, s |
|---|---:|---:|---:|---:|---:|---:|
| Fixed control | 65.31 | 216.5 | 785.2 | 1.604 | 0.169 | 0.166 |
| Auto 1 | 65.31 | 187.2 | 785.1 | 1.101 | 0.167 | 0.162 |
| Auto 2 | 65.33 | 208.2 | 787.8 | 0.844 | 0.426 | 0.171 |
| Auto 3 | 65.33 | 219.2 | 786.5 | 0.339 | 0.170 | 0.171 |

The fixed control also succeeded. The measured benefit is free swap
capacity under load. A single control and three follow-up runs do not
establish a speed improvement or isolate the effect of the reserve from
output staging. The median automatic round trip was 19.94 seconds.
Round trip includes both integrity tests, both extractions, recompression
and hashing. Automatic extraction times include staging and publication.
Guest startup and graphical launch are excluded.

The reserve activated with 92,596, 92,364 and 107,688 KiB of swap free
respectively. Swap minima and aggregate physical ZRAM pool peaks come
from 66 samples per run, starting after the initial reserve decision.
The separate reserve peak is the kernel high-water mark for its compressed
pool, including a 20 KiB peak in the last run. Pool figures exclude device
metadata. Service memory is the cgroup peak at the final load measurement.
The measures have different scopes and should not be summed.

## Test design

The input was the 64 blocks from F2, in order, compressed as one 256 MiB
member named `single.bin`. The ZIP occupied 201,901,883 bytes. The host
checked both hashes by streaming the ZIP and its decompressed member.

| Item | SHA-256 |
|---|---|
| Input ZIP | `f3eb3fda3622aab85ed41a23ad391f2fdc143f11fdb7e657c79227bbe1ee99e0` |
| Uncompressed file | `f37aa1755df2d21d2d2653ea350b23054631f3dddd55534e19423aa39aef04d1` |

Each run used a fresh Seagate overlay, QEMU 11.1.2 with HVF, two virtual
CPUs, 1 GiB RAM, Linux 7.3.4-zuno-m12, FEX 2612.1 and Wine 10.0. The QA
profile retained F2's modified Wine server, eight-second exit threshold,
4 MiB background writeback threshold, 12 MiB dirty limit, 384 MiB service
soft limit and 768 MiB hard limit. These changes are confined to the VM.

Windows x64 7-Zip 26.06 File Manager opened the input as `C:\work\mixed.zip`.
The Windows CLI ran in the same service, tested the ZIP, extracted the
member in one command, rebuilt the ZIP, retested it and extracted it again
to a separate folder. Each command had to return success. The runner
compared both extracted files to the expected SHA-256. It checked the
visible file name and sizes before and after switching to native apps.

A private, non-swappable filesystem held 224 MiB of random data as a
background task repeatedly read 320 MiB from the virtual disk. The test
saved, searched for and reopened amber.txt, silver.txt and coral.txt in
Files, checked each preview and on-disk hash, and moved keyboard focus in
Settings. The 2 s limit applies to each action's acknowledgement, excluding
typing and screenshot processing. The pressure period extends beyond the
archive operations. The file manager stays open throughout.

## Automatic profile

- Check free swap before launch and during the load. Below 192 MiB free,
  add a lower-priority 256 MiB logical Zstandard device with a 64 MiB pool
  limit. Keep the original 512 MiB ZRAM device at priority 100 and the
  reserve at 90. No disk swap or additional guest RAM is required.
- Stage each extraction on the destination filesystem. Verify the expected
  length and digest, flush the file and link it to the final name without
  replacing an existing entry. Separate negative tests cover short output,
  an incorrect digest at the correct length and an existing destination.
- After the workload and Windows service stop, check for more than 320 MiB
  available RAM before draining and removing the reserve. Verify the
  original swap capacity, no remaining service-user processes and clean
  shutdown. This is a QA lifecycle hook. If the drain check fails, the test
  stops and the temporary device remains until guest shutdown.

## Evidence and limits

The runner verified the pinned release index, CMS and source inventory.
The full 1 GiB slot B readback matched the previous record. Its first
411,312,128 bytes matched the signed ARM64 root digest. Both frozen
source disks and all four test overlays passed qemu-img checks. None of
the four overlays allocated blocks in slot B. The FEX/Wine changes,
ZRAM module and reserve hook are unsigned test components. The experiment
did not change the release or integrate these components into the installer.

The result applies to a known single file with a trusted hash. F2's
intermittent failures during unbatched extraction of 64 separate members
remain a separate case. Retain F2 batching there. Before enabling this
in the launcher, test interrupted extraction, insufficient space, a busy
reserve at exit and overlapping app sessions with different lifetimes.

HD2 holds `ZunoOS/build/f3-r1`. See `metrics.csv`, `parent-readback.json`,
`single256.json`, `arm64/<trial>/` and `prototype/`. The ZIP, payload and
large virtual disks are on Seagate under `ZunoOS-f3-r1`. Reproduction
instructions are in `scripts/f3/README.md` relative to the project or the
archived prototype. The checksum manifest covers the HD2 evidence only.
