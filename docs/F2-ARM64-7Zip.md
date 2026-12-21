# F2 | Concurrent Windows and native apps on ARM64

15 December 2026 · ZunoOS 1.3.16 Managed Alpha, slot B · ARM64 QEMU only

**F2 passed for these three batched trials.** Keep the profile experimental.
The 256 MiB single-command extraction remains unreliable. The workaround
extracts up to 16 known 4 MiB files at once, flushes them and continues.
It leaves the original ZIP intact. One very large member and arbitrary
third-party archives need their own tests.

## Final profile

| Trial | Extracted MiB | CLI time, s | Pressure, s | Service peak, MiB | ZRAM pool peak, MiB | Lowest available, MiB | Slowest save / open, s | Settings Tab, s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 64-16 | 64 | 8.86 | 65.28 | 387.1 | 27.1 | 226.5 | 0.595 / 0.172 | 0.171 |
| 256-5 | 256 | 22.95 | 65.31 | 389.0 | 31.1 | 208.9 | 0.852 / 0.171 | 0.171 |
| 256-6 | 256 | 26.35 | 65.6 | 388.0 | 28.0 | 190.8 | 0.342 / 0.172 | 0.171 |

The CLI time covers test, extraction, hashing, rebuild, retest and second
extraction through final hashing. It excludes guest boot and GUI launch.
The service peak comes from cgroup memory.peak through the last sample.
ZRAM shows sampled physical pool use across the guest. The 512 MiB logical
device reached zero free slots during both 256 MiB trials. No final guest
reported an OOM kill. These peaks have different scopes and are reported
separately. This is a stress result for one fixture and a small set of
native apps, with no claim about general Windows support.

## Workload

Each attempt started from a fresh child of the same read-only installed 7-Zip
fixture on Seagate. The signed image, the user data in the parent and the
production keys stayed untouched. The guest used QEMU HVF, two virtual CPUs,
1 GiB RAM, kernel 7.3.4-zuno-m12, FEX 2612.1-1~n and Wine 10.0. The optional
FEX runtime, test ZRAM module and Wine server changes are unsigned. No
Windows installation was involved.

The host generated deterministic 4 MiB files with three parts pseudorandom
data to one part repeated text. It independently read the ZIPs and verified
each member. The 16-file ZIP was 50,456,609 bytes. The 64-file ZIP was
201,858,977 bytes. Dataset sizes below refer to their extracted content.

Windows 7-Zip 26.06 x64 File Manager opened the ZIP. The Windows CLI in the
same service tested and extracted the original, rebuilt it at compression
level 1, tested the new ZIP and extracted it to a separate folder. All Windows
commands had to return zero. Both output sets had to match the source
SHA-256 manifest. The test records the rebuilt ZIP digest separately because
the container metadata and compression settings may change.

The operator workload switched to native Files, saved and searched for
amber.txt, silver.txt and coral.txt, reopened them, checked preview text
and compared each on-disk SHA-256. Settings opened the keyboard list and
moved focus with Tab. The test returned to 7-Zip, compared the visible
listing, closed it, checked that the service UID was idle and shut down.
The GUI stayed open throughout the stress interval. The CLI jobs ran
sequentially during part of it. The note checks were in-session only.

## Failure investigation

The first attempt, 64-1, failed because UID 992 could not read the private
host script. The harness now stages a read-only copy within the guest.
64-2 stopped after the service disappeared. Subsequent diagnostics revealed
Wine server SIGKILL events affecting the translated CLI. In 64-6, PID 983
mapped to wineserver64, which generated signal 9 for 7z.exe PID 1180. The
guest OOM counter stayed at zero. The harness rejects a nonzero exit even
if the preceding 7-Zip text reported success.

| Attempts | Change or observation |
|---|---|
| 64-3 to 64-5 | Reproduced on the original profile, with 768 MiB ZRAM, and with a 512 MiB soft limit. |
| 64-6 to 64-8 | Earlier writeback alone, a temporary 640 MiB soft limit and launching via cmd.exe each failed. |
| 64-9 to 64-11 | Deferring disk reads, selecting one worker and temporarily lifting the soft limit each failed. |
| 64-12 | Preflight stopped a Wine server mismatch between the two overlay views. Both views now require the same verified binary. |
| 64-13, 64-14 | An approximately two-second Wine exit window passed twice at 64 MiB. |
| 256-1, 256-2 | Both two-second attempts failed at the first extraction. One Files save took 4.646 seconds. |
| 64-15, 256-3, 256-4 | Eight-second threshold and earlier writeback passed 64 MiB and the first 256 MiB run. Wine terminated the second 256 MiB extraction during the repeat. |

Wine's [server process cleanup](https://github.com/wine-mirror/wine/blob/wine-10.0/server/process.c#L565-L588)
increases the wait between process checks before forced termination.
The final test patch changes the threshold from half a second to eight
seconds. It keeps a finite timeout. This can delay cleanup of a genuinely
stuck process. The trace supports an exit timing problem. It does not
establish which part of process teardown was slow.

The final profile also starts guest writeback at 4 MiB of dirty data with a
12 MiB dirty limit. These VM-wide settings were temporary. They can reduce
bulk throughput and need separate evaluation before any OS-wide adoption.
The evidence qualifies the combination. It cannot isolate the effect of
each setting. The base F1 profile still uses Zstandard, 512 MiB logical
ZRAM with swappiness 100 and no disk swap, MemoryHigh 384 MiB and
MemoryMax 768 MiB. 7-Zip used one worker for the final CLI tests.

## Pressure and acceptance criteria

A private tmpfs with swapping disabled held 224 MiB of random data. A
background worker repeatedly read 320 MiB from the guest virtual disk
with three-second pauses. About once per second the runner checked guest
memory, page scans, OOM kills, remaining swap, physical ZRAM pool use and
presence of the GUI and CLI. The audit requires at least 60 seconds,
increasing page scans, continued GUI presence and overlap with the CLI.
Files save and reopen acknowledgements and Settings focus must each take at
most two seconds, using the earlier native Files pressure budget. These
times exclude typing, screenshot capture and OCR.


## Evidence

The runner checked the release CMS, pinned index and source inventory.
The final guests checked the replacement server checksum in both mount
views and matched the running server mapping to its inode. The test server
is 669,968 bytes. The full Wine build was outside this test. Debian's
repacked source lacked a generated Vulkan header for full makefile
generation. The test used the server sources, generated configuration
header and an x86-64 cross-build. Use a native package rebuild and signed
qualification before distribution.

HD2 contains the report, screenshots, hashes, per-trial boot logs and
prototype under `/Volumes/Macintosh HD2/ZunoOS/build/f2-r1`. The CSV
contains the completed profiles. Revision 3 identifies the final batch
tests. The boot folders also retain incomplete and failed attempts.
See `parent-readback.json` for the independent signed slot B comparison,
and `prototype/scripts/f2/README.md` for reproduction instructions.
Seagate holds the VM children and test data under
`/Volumes/Seagate/ZunoOS-f2-r1`. Physical ARM64 remains pending.
