from pathlib import Path
import json
E=Path('evidence/m14.8-r1');r=json.loads((E/'verified-results.json').read_text());assert not r['production_release_approved']
s='''ZunoOS M14.8 — native System details

Verified development milestone on x86-64 and ARM64 in QEMU. Bulk artifacts are
on Macintosh HD2. Physical ARM64 and current ThinkPad M14 testing remain pending.
USB unchanged; overall M14 production release remains open.

The existing C++ desktop now offers System details from Home or F12, with
keyboard/pointer Refresh and Back. It displays architecture, kernel, image
version, booted slot, a memory snapshot and the last update-request state.
Returning preserves the previous page and unfinished file text. Entering clears
an unfinished power confirmation. Memory is a requested snapshot, not a live
monitor. Last-request state is not an assertion that the system is up to date,
nor authorization to reboot. No installer or network updater was added.

The existing Rust controls broker serves a fixed, bounded, read-only SYSTEM
request. Fixed files and a strict versioned response avoid caller-supplied paths;
identifiers, credentials and raw request IDs are not returned. The desktop socket
retains UID996-only authorization: external probes verify desktop access, UID993
filesystem refusal, root peer refusal and argument/path-injection refusal. The
broker exits on idle, and the page never polls. No new resident service, database
or dependency was introduced. No general same-UID isolation claim is made.

Native preflights run for both ABIs, including malformed/oversized/partial frame
rejection, stale-value clearing, unavailable-server rendering, both palettes,
draft preservation and existing file/search/appearance/recent/quick/keyboard/
panel/Trash regressions. Ordinary QEMU boots use the normal initrd and no QA
share or observer, both with and without zuno.qa=1. They exercise native System
open/refresh/back/Home entry, no automatic polling, file save, Settings maximize/
restore, read-only document grant, wrong/correct password and native shutdown.

Separate diagnostic workflows verify user/recovery boots, signed candidate B,
unhealthy-B fallback and signature refusal. System shows actual slot/version and
last-request state in every workflow. The inherited lifecycle, private endpoint,
notification ownership, bus policy, unlock and update regressions remain gates.
Diagnostic tools live only in bounded RAM from the explicit diagnostic initrd;
the normal root/initrd remain free of automated observers and dedicated QA ELFs.
Manual hardware diagnostics remain available. No new Windows/macOS/mobile or
physical suspend qualification is claimed. Uninstrumented B migration, production
trust/credentials and full login-manager lifetime remain pending.

Only four /usr/lib/zunoos ELF paths intentionally change: three C++ desktop role
copies and the Rust controls broker. Seven retained project ELFs, kernel
7.3.4-zuno-m12, signed drivers, normal initrd, updater and existing security
policies remain unchanged. The sample C++ copy and two hash manifests also change.
Both ABI ELF audits enforce 4KiB LOAD alignment, no writable executable LOAD,
non-executable stack, RELRO and <=64KiB growth per changed native executable.
Root growth budget is <=256KiB; the external probe budget is <=32KiB, and all
external tools fit a 2MiB diagnostic tmpfs.

Fourteen fresh QEMU workflows, stopped-disk read-only state/GPT/slot/boot/payload
checks, compiled-source provenance, original screenshot review, two complete
artifact reads/freeze, clean compiler shutdown and container check precede
acceptance. Runtime and audit input hashes are retained. Local publication is
separately read back. Detailed evidence: evidence/m14.8-r1/verified-results.json.

Measurements are diagnostic user-workflow results, not ordinary clean-boot RAM.
2 CPUs, 1GiB RAM, no NIC, 1024x768, raw HD2 test disks; ARM virt EFI/HVF/4KiB and
x86 Q35 BIOS/TCG. RAM = MemTotal minus MemAvailable, three samples. Quiet CPU uses
six 30-second windows excluding idle/iowait. No build, audit or bulk hash reads
during target runtime; no cache dropping or raised time/resource limits.
Median RAM must stay <=M14.7+16MiB and every quiet CPU window <=3%.

'''
for a,d in r['results'].items():
 s+=f"{a}: diagnostic idle median {d['idle_median_mib']:.3f} MiB; samples "+', '.join(f'{v:.3f}' for v in d['instrumented_idle_ram_mib'])+f"; max quiet CPU {max(d['quiet_cpu_percent']):.3f}%; compressed root {d['root_bytes']} bytes; growth from M14.7 {d['root_growth_from_M14_7_bytes']} bytes.\n"
Path('docs/M14.8-results.txt').write_text(s)
