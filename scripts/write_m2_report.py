#!/usr/bin/env python3
"""Generate the human-readable M2 report exclusively from verified run records."""
import json, statistics
from pathlib import Path
from measure import REPO, summarize

evidence=REPO/'evidence/m2'
summary=summarize(evidence)
rows=[json.loads((evidence/f'{a}-run{i}.json').read_text()) for a in ['amd64','arm64'] for i in range(1,4)]
def stat(a,key):
    s=summary[a][key]
    return f"{s['median']:.2f} ({s['min']:.2f} to {s['max']:.2f})"
text='''# ZunoOS M2 verified console baseline

Verification date: 12 November 2026 Asia Kolkata.

M2 establishes a repeatable console baseline on both x86-64 and ARM64. This report contains observed QEMU results, not desktop, physical-device or minimum-hardware claims. The operating system is named **ZunoOS**; earlier M0–M1 records retain the former working name as historical evidence.

## Results

Values are the median and observed minimum-to-maximum across **three measured boots per architecture**. Each RAM estimate is the median of three snapshots; PSS is collected in one separate scan per boot. One preceding warm-up boot per architecture is excluded. The rejected development pilot is also excluded.

| Architecture | RAM used estimate MiB | Readable process PSS MiB | Console target seconds | Startup finished seconds | Host readiness seconds |
|---|---:|---:|---:|---:|---:|
'''
for a,label in [('amd64','x86-64'),('arm64','ARM64')]:
    text+=f"| {label} | {stat(a,'idle_memory_mib')} | {stat(a,'process_pss_mib')} | {stat(a,'console_target_seconds')} | {stat(a,'startup_finish_seconds')} | {stat(a,'ready_host_seconds')} |\n"
text+='''
There are six measured boots and eighteen settled memory samples in the headline results. With three boots per architecture, the range is descriptive; it does not establish tail latency or a confidence interval. No service failures were present at the final checkpoint of any accepted run.

## RAM budget accounting

The primary Linux RAM estimate uses kernel-reported usable RAM. Guest-reserved or excluded memory is outside MemTotal. The configured-budget view below keeps that difference visible. Configured minus available includes reservations; it is not a claim that every unavailable page is actively allocated.

| Architecture | Kernel reported total MiB | Configured minus kernel total MiB | Configured minus available MiB |
|---|---:|---:|---:|
__BUDGET_ROWS__

## What was measured

- **RAM used estimate:** `(MemTotal - MemAvailable) / 1024` in MiB. This estimates unavailable memory within kernel-reported usable RAM. Reserved memory excluded from MemTotal is shown separately above. Raw `/proc/meminfo` is retained.
- **Readable process PSS:** one scan after the RAM window, summing `Pss` from successfully read `/proc/PID/smaps_rollup` files. PSS apportions shared pages, avoiding RSS double counting. It is a separate post-window diagnostic, not an amount to add to the RAM estimate. Skipped kernel or transient process entries are counted; a complete per-process census is not claimed.
- **Cache proxy:** `Cached + SReclaimable - Shmem`, saved per sample. This is a diagnostic approximation of file cache and reclaimable slab, not a disjoint accounting category.
- **Selected kernel counters:** `SUnreclaim + KernelStack + PageTables`, saved per sample, plus slab separately. These counters do not account for every kernel allocation and must not be treated as total kernel RAM.
- **Console target:** `multi-user.target` activation timestamp, in seconds since the guest's monotonic boot origin. It indicates the systemd console target, not an interactive login, application launch or GUI readiness.
- **Startup finished:** the systemd manager's finish timestamp. The probe starts as a simple service from a timer after the target, so its idle wait does not delay startup completion.
- **Host readiness:** wall time from starting QEMU to receipt of the readiness marker, sampled at 50 ms. It includes emulator launch and telemetry delivery. Image checksum time is excluded.

The readiness marker precedes a 60-second settling wait. Three memory samples follow, with at least five seconds between collection operations. Each snapshot includes the small probe process; all three memory snapshots are read before the single PSS scrape. Guest CPU idle plus I/O-wait counters cover the lightweight RAM sampling interval and include its probe activity; the expensive PSS scrape follows that interval. They are diagnostics, not idle-power or battery results.

## Environment and repeatability

The host was an Apple M2 Max with 12 logical CPUs and 32 GiB RAM, running macOS ARM64. QEMU was version 11.1.2. Both fixtures used TCG software emulation, 2 vCPUs, 1024 MiB configured guest RAM, virtio block storage, a serial console and no guest network. The x86-64 fixture used `q35` and CPU `max`; ARM64 used `virt` and `cortex-a72`.

Boots used direct kernel/initramfs loading, with no firmware or bootloader. Every boot used snapshot disk mode and the same checksum-verified per-architecture image. Host caches were not flushed; reading all payloads for checksum verification warms the host cache before every boot. These are fresh guest boots with warm host caches, not physical cold-power-on measurements.

The builder VM was shut down before the controlled suite. Runs alternated ARM64 and x86-64, sequentially. Host load averages were recorded before and after each run; unrelated host workload was not controlled. Different emulated CPU models and translation paths prevent an Intel-versus-ARM hardware performance conclusion.

Each image uses the same fixed Debian archive snapshot; package inventories record every installed version. Each raw ext4 file has a 1536 MiB logical allocation. Neither that allocation nor host sparse-file size establishes a minimum installation size. Kernel, initramfs, configuration, package inventory and image hashes are included with the evidence.

## Issues found and resolved

1. **The M1 checkpoint preceded full console startup.** The evidence service is now activated by a timer after `multi-user.target`. The default target is explicitly the console target.
2. **The old elapsed metric mixed startup and evidence collection.** The host runner now records readiness separately from total measurement wall time. Guest target and manager timestamps provide independent boot-stage measurements.
3. **Journald split shell-generated key/value records.** The development pilot was rejected by the strict parser. Each timestamp is now emitted by one `printf` call. The corrected probe was installed offline, compared byte-for-byte with its source, and both filesystems passed read-only checks before the suite. The pilot and update logs remain in the evidence.
4. **The shared-folder image export stalled.** The incomplete export was replaced through a localhost-only builder transfer and passed full payload checksum verification. The builder was stopped and the forwarding endpoint closed before measurement. The exact shared-folder stall cause was not established; the transfer workaround is verified.

The accepted console results do not justify speculative kernel or service removal. Further tuning should use workload profiles and preserve recovery, security and device support. Desktop memory budgets remain to be tested after graphics is added in M3.

5. **Mixed-phase sampling exceeded the RAM stability limit.** The initial full attempt failed its preset 5 MiB stability gate on the last x86-64 boot: estimated RAM rose by 6.4 MiB after the first PSS scrape. RAM and PSS phases are now separated. All three RAM snapshots precede one PSS scrape, and the entire cohort was rerun on both architectures. The initial attempt remains in `evidence/m2-attempt1/` and contributes no headline results.

6. **Boot-time filesystem checking was missing.** A final log audit found a skipped-fsck warning. The image now includes e2fsprogs, explicitly declares the target root format as ext4, regenerates its initramfs after fstab configuration and checks that both the dispatcher and ext4 checker are present. Both architectures were rebuilt and the entire benchmark cohort rerun. The parser rejects the missing-fsck warning. Pre-fix measurements remain in `evidence/m2-before-fsck/` and are excluded from headline results.

## Individual measured boots

| Architecture | Run | Console target s | Startup finished s | Host readiness s | RAM estimate MiB | Process PSS MiB |
|---|---|---:|---:|---:|---:|---:|
'''
for r in rows:
    text+=f"| {r['arch']} | {r['label']} | {r['console_target_seconds']:.3f} | {r['startup_finish_seconds']:.3f} | {r['ready_host_seconds']:.3f} | {r['idle_memory_mib']:.3f} | {r['process_pss_mib']:.3f} |\n"
text+='''
## Verification and reproducing the result

The Rust runner tests and the Python analysis tests cover wrong architectures, failed units, corrupt artifacts, unsafe manifest entries, malformed/incomplete measurements, insufficient settling and unstable memory. Formatting and Clippy checks are recorded. The analysis uses Python standard-library test tooling; first-party OS and build-runner development remains C++ and Rust, with shell/Python used for build and measurement orchestration.

The source commit, source-input hashes, environment configuration, raw serial logs, result logs, per-boot JSON, `runs.csv` and `summary.json` are under `evidence/m2/`. Each JSON record includes the serial-log hash. Historical results have not been rewritten under the new name.

To repeat in a fresh output directory, build the two images as documented in `docs/builder.md`, verify their manifests, build the release `zuno` tool and run `scripts/measure.py run --output evidence/m2-repeat` using Python 3. The script refuses to overwrite existing run evidence. `scripts/measure.py summarize` and `scripts/write_m2_report.py` regenerate the tables from accepted records. The raw images and compiler output are excluded from the source archive.

References for metric semantics: [Linux 6.12 proc documentation](https://www.kernel.org/doc/html/v6.12/filesystems/proc.html) and [Debian systemd-analyze documentation](https://manpages.debian.org/trixie/systemd/systemd-analyze.1.en.html).
'''
budget=[]
for arch,label in [('amd64','x86-64'),('arm64','ARM64')]:
    cohort=[r for r in rows if r['arch']==arch]
    total=statistics.median(statistics.median(s['total_mib'] for s in r['samples']) for r in cohort)
    used=statistics.median(statistics.median(1024-s['available_mib'] for s in r['samples']) for r in cohort)
    budget.append(f'| {label} | {total:.2f} | {1024-total:.2f} | {used:.2f} |')
text=text.replace('__BUDGET_ROWS__','\n'.join(budget))
(REPO/'docs/M2-report.md').write_text(text)
(REPO.parent/'ZunoOS_M2_Verified_Results.md').write_text(text)
print(text)
