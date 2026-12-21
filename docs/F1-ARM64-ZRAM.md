# F1 | ARM64 memory use with FEX, Wine and Windows 7-Zip

15 December 2026 · ZunoOS 1.3.16 Managed Alpha · QEMU only

**Recommendation for the 1 GiB test profile** — Use Zstandard on a 512 MiB
logical ZRAM device with a 384 MiB soft service limit. The median estimated
footprint fell by 277.3 MiB (45.7%). Median guest memory available increased
by 293.6 MiB. There was a small launch cost of 0.290 seconds to window focus.
Keep this profile optional while testing larger archives and other apps.

## Cold launches

Each attempt started in a fresh QEMU child with an already installed 7-Zip
and the same saved ZIP. Successful trials supply the medians and ranges.
Memory figures are in MiB. Allocation is physical ZRAM pool use. The estimate
adds service PSS and allocation per run before taking the median, so the
columns need not add up exactly.

| Profile | Passed | Service PSS | Allocation | Estimate (range) | Guest available | Service peak | Focus in seconds (range) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Original, no swap | 3/4 | 606.8 | 0 | 606.8 (604.6–624.9) | 143.7 | 768.0 | 5.548 (5.312–5.726) |
| Zstandard, 384 MiB soft limit | 3/3 | 307.7 | 20.7 | 329.5 (321.2–332.1) | 437.3 | 387.5 | 5.838 (5.750–6.051) |
| LZO-RLE, 384 MiB soft limit | 3/3 | 313.3 | 28.4 | 343.0 (334.3–343.5) | 420.2 | 391.8 | 5.771 (5.635–5.898) |
| Zstandard, original limits, single control | 1/1 | 587.1 | 2.0 | 589.1 | 220.5 | 768.0 | 5.256 |

One control run suggests the soft limit matters. ZRAM with the original
limits still reached the 768 MiB ceiling. LZO-RLE saved 0.067 seconds to
focus relative to Zstandard and had lower median cumulative full memory
stall time in the service (210 vs 303 ms, baseline 41 ms). The focus
ranges overlap. Zstandard used about 13.5 MiB less RAM at the median,
which drove the choice for this low-memory configuration.

**Failure retained** — The first original-profile launch, off-0-1, started
the service but did not transfer focus within 45 seconds. The controller
stopped that VM. The log and checkpoint do not establish why. Extra
diagnostics were added for subsequent timeouts. Three subsequent baseline
boots passed. This sample is too small to establish a reliability improvement.

## What was tested

- QEMU 11.1.2 with HVF, two virtual CPUs, 1 GiB RAM, Linux 7.3.4-zuno-m12
  aarch64, slot B. No guest NIC, licensed Windows installation or nested VM.
  Each test used a temporary QA console and the existing boot restoration hook.
- FEX 2612.1-1~n and Debian amd64 Wine 10.0, Windows 7-Zip 26.06 x64.
  The test used the previous installation and its 35-byte text fixture.
  The app ran under an unprivileged service account. The 768 MiB hard
  limit stayed in place for all profiles. Baseline had no swap and
  swappiness 60. Compressed profiles used guest-only swappiness 100,
  priority 100, no swap on disk and no ZRAM writeback. The 512 MiB
  capacity is logical. Only the compressed pool is counted in the estimate.
- Each successful trial reached window focus and passed the screenshot check.
  The 749 × 64 pixel address and listing area matched the prior reference
  after alignment. After Alt+F4, Windows 7-Zip tested and extracted the ZIP.
  The text matched byte for byte. Silent uninstall removed both executables
  and preserved the ZIP and text. The service UID had no residual processes.
  No OOM kills were recorded in completed runs. All ten shut down cleanly.
  Wine logged menu-builder and Bluetooth driver issues outside this test.
- Launch time runs from the host service request to the desktop losing focus.
  A screenshot verified the window separately. This timing excludes VM boot,
  ZRAM setup and first installation. Host caches were not flushed.
  The guest sampled the service about 4 and 12 seconds after focus. The table
  uses the later sample. PSS sums proportional resident pages across service
  processes. The ZRAM term uses the whole device's mm_stat mem_used_total.
  This estimate excludes other kernel overhead. Guest MemAvailable gives a
  separate system-wide measure. The cgroup memory.peak spans service launch
  to the second sample and excludes later CLI and uninstall work.

## Release boundary

The stock ARM64 configuration has swap and zsmalloc enabled but lacks ZRAM.
A disposable compiler VM built a 61,248-byte module with both compressors.
The test loaded it from read-only media in disposable guests. The module,
FEX and Wine remain unsigned QA additions. No release images or production
keys were changed. Integrate the driver into a signed candidate and repeat
under multi-app pressure with large, less compressible files before enabling
this by default. Physical ARM64 testing remains pending.

## Verification record

The runner checked the pinned 1.3.16 CMS, release index and inventory.
An independent read of slot B matched the signed 411,312,128-byte root
digest and the previous full 1 GiB partition hash. QEMU disk checks and
allocation maps confirmed that all ten completed children inherited slot B
unchanged. Each of the eleven attempts had a distinct guest boot ID.

| Object | SHA-256 |
|---|---|
| Signed root payload | `e46cf28163bd819f5f4cf32c6df3549ae02502950430e37323209869d4d77ca3` |
| Test module | `05b8af1716133f7b9115a4a8a386caa752510faa01079e624bc983cb51dc99a0` |
| ZIP | `42e5c478d6266a53a5717d578e4283716415e1c1c5866c1ce1bc155e00fc9997` |
| Recovered text | `463a0c20b285df74241e8e6d33f7a18d6dcd4b4f6b459b1b3a6f70ef63c9eebe` |

HD2 evidence lives under `/Volumes/Macintosh HD2/ZunoOS/build/f1-r1`.
See `trials.csv`, `summary.json`, `parent-readback.json`, per-boot logs
and screenshots under `arm64`, plus `prototype/scripts/f1/README.md`.
The VM overlays, module and payload remain under `/Volumes/Seagate/ZunoOS-f1-r1`.
From the evidence folder run `shasum -a 256 -c SHA256SUMS` to check file integrity.
