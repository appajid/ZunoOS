from pathlib import Path
import json
E=Path('evidence/m14.10-r2');r=json.loads((E/'verified-results.json').read_text());assert r['status']=='M14.10 private System report export verified'
s='''ZunoOS M14.10 — private System report export

Verified bounded desktop development milestone on x86-64 and ARM64 in QEMU.
Artifacts on Macintosh HD2. Physical ARM64/current ThinkPad M14 testing pending;
USB unchanged. Overall M14 production release remains open.

System now has Save report [S], available by keyboard and pointer. It saves the
last validated manual snapshot as a private plain-text file in Personal, using
system-report-001.txt through system-report-128.txt. Existing files, symlinks and
directories are skipped; no overwrite or caller-supplied path. Invalid, absent
or pending snapshots cannot export. Saving preserves the Files draft/location.
Refresh is explicit; there is no new timer, service, database or dependency.

Reports contain profile, architecture, kernel, image version, booted slot,
available/total KiB and last update-request state/source. They explicitly label
snapshot memory and warn that request state is not restart approval. They omit
machine identity, credentials, request IDs, network secrets, personal paths,
user draft and logs. Mode0600 and ordinary desktop UID ownership are verified.
Descriptor-relative O_EXCL/O_NOFOLLOW creation, <=2KiB content, a fixed 128-name
limit, file/parent sync and failed-new-file cleanup bound the writer. No general
same-UID confidentiality or arbitrary physical power-loss guarantee is claimed.

Both ABI native preflights cover exact format, private regular-file modes,
non-overwrite, symlink/directory skipping, invalid snapshots, absent storage,
exhaustion, pending/failed refresh and draft preservation. A real RLIMIT_FSIZE
partial-write failure verifies cleanup and preserved existing content. Existing
file/search/appearance/recent/quick/keyboard/panel/Trash tests remain gates.
ARM R1 uses the final source. The initial x86 R1 copied a temporary System-log
label edit and is not an accepted product build; no payload or target runtime
used it. Fresh x86 R2 recompiles and reruns the complete preflight on final
source. Exact SDK-to-current-source and installed-binary provenance is audited.

Sixteen QEMU workflows: six ordinary normal-initrd desktop boots with no QA
share/observer, plus ten explicit diagnostic regression workflows. Ordinary A
saves the report, reopens it, then cold-boots the same disk and reopens the
unchanged report and custom note. A separate bare-QA-flag boot still activates
no observer and exercises pointer export. Every diagnostic user/recovery/update/
fallback/signature-refusal final state exports and reopens the real report.
Exact saved bytes match the snapshot captured immediately before export,
including actual version/slot/request state. User history metadata is checked
exactly; the cold chain legitimately remembers both the report and custom note.

Inherited GUI/PAM/file-grant/private-endpoint/lifecycle/locked-crash/bus/connection
ownership, signed update, unhealthy-B fallback and modified-signature refusal
remain regression gates. Diagnostic tools stay only in the separate diagnostic
initrd/RAM workflow. Normal roots/initrd omit automated agents and dedicated QA
executables. Manual hardware diagnostics remain. Ordinary candidate-B boot and
persistence coverage from M14.9 is separate; fully ordinary A-side installation,
production trust/credentials/verified boot and full login-manager lifecycle are
still open. No new Windows/macOS/mobile/physical suspend qualification.

Four /usr/lib/zunoos ELF paths intentionally change: three C++ desktop roles and
Rust controls (profile marker only). The sample C++ copy and two hash manifests
also change. Seven other project ELFs, kernel7.3.4-zuno-m12, signed drivers,
updater, normal initrd and existing security policies remain M14.8-identical.
ELF audits enforce architecture, 4KiB LOAD alignment, W^X/NX/RELRO and <=64KiB
native growth each. Root growth <=256KiB; external tools <=2MiB/probe <=32KiB.
No new resident daemon or dependency. Source exceptions and baseline diffs saved.

Measurements: explicitly diagnostic user runs, after an actual report export,
not ordinary clean-boot RAM. Same 2CPU/1GiB/noNIC/1024x768/rawHD2; ARM virt
EFI/HVF/4KiB, x86 Q35 BIOS/TCG. Three RAM samples = MemTotal-MemAvailable; six
30-second quiet CPU windows exclude idle/iowait. Median RAM <=M14.8+16MiB and
quiet CPU <=3%. No build/audit/bulk hashes during runtime, cache dropping or
raised budgets. This is not a controlled boot-speed or hardware benchmark.

Independent stopped-disk read-only state/GPT/slot/boot/payload audits verify
report exact contents/modes/ownership, expected recent metadata, preserved
inherited user tree/credentials/identity/receipts, normal/diagnostic separation,
component identity and compiled source provenance. Original screenshot review,
two complete artifact reads/freeze, clean compiler shutdown/container check and
local publication readback precede closure. Private signing keys excluded.

'''
for a,d in r['results'].items():
 s+=f"{a}: diagnostic idle median {d['idle_median_mib']:.3f} MiB; samples "+', '.join(f'{x:.3f}' for x in d['instrumented_idle_ram_mib'])+f"; max quiet CPU {max(d['quiet_cpu_percent']):.3f}%; compressed root {d['root_bytes']} bytes; growth vs M14.8 {d['root_growth_from_M14_8_bytes']} bytes.\n"
s+='\nRetained R1 runtime failure: the first cold-boot controller expected document-open count1, but Settings correctly restored count1 and a new readonly grant produced count2. R2 explicitly requires restore with no grant and fresh count2, uses fresh disks, and reruns all16 workflows. Product source unchanged; no budget raised.\n\nEvidence: evidence/m14.10-r2/verified-results.json. See M14.10-reproduction.txt.\nPhysical ARM64 pending; USB unchanged; production release not approved.\n'
Path('docs/M14.10-results.txt').write_text(s)
