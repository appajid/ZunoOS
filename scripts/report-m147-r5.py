from pathlib import Path
import json
E=Path('evidence/m14.7-r5');r=json.loads((E/'verified-results.json').read_text());assert r['production_release_approved'] is False
s="""ZunoOS M14.7 — automated QA payload separation

Native-only x86-64/ARM64 QEMU development milestone. Artifacts on Macintosh HD2.
Overall M14 production release remains open. Physical ARM64/current ThinkPad
M14 testing pending; USB unchanged.

The normal v1/v2/badboot slot roots omit both automated observers, dedicated QA
executables, /usr/lib/zunoos/qa, ipc-check, shell-probe and automated boot-evidence
units. Eleven retained project ELFs (ten in intentional badboot), production
services/configuration, kernel 7.3.4-zuno-m12, signed drivers and normal initrd
remain byte-identical to M14.6. Manual hardware diagnostics/keytrace remain.
No new resident service or product native code. Existing package labels still
contain +qa; development trust and synthetic credentials remain. Not a production
image, verified-boot chain, credential/key-custody or arbitrary-app certification.

Four actual ordinary QEMU boots, two per ABI, use the unchanged normal initrd
and no QA share. Each unlocks encrypted state, reaches a healthy native desktop,
saves custom text, opens Settings, maximizes/restores it, grants read-only file
access, rejects a wrong PAM password, accepts the correct one and shuts down
through the desktop. The second boot has zuno.qa=1 alone: it still produces no
observer/test protocol. Offline read-only audits verify saved text/ownership/mode;
these independent fresh disks are not a new reboot-persistence chain.

Ten separate diagnostic workflows retain the full M14.6 regression suite: user
GUI/runtime/private endpoint/lifecycle/intentional locked crash/PAM/bus checks,
recovery-key boot, signed B update, unhealthy-B fallback and signature refusal.
Diagnostic-only initrd = unchanged original prefix plus precisely two audited
newc files (conditional hook and ORDER). On explicit diagnostic clones it loads
six checksum-verified external tools into bounded 2MiB tmpfs, unmounts the 9p tools
share, then creates a transient observer unit under /run/systemd/system. No test
hook/agent/unit is added to the normal root or initrd. Update/fallback regression
is instrumented; uninstrumented candidate-B migration remains pending.

A fifteenth controlled ARM64 diagnostic workflow requests worker suspension
across the original 180-second caller window, resumes it, and verifies that an
explicit final status reports real signature refusal without booting B. Its
observer changes exist only in external RAM tools; normal payloads stay unchanged.
The clean audited recovery disk supplies its template; saved files, failed
receipt, zero B, GPT and diagnostic boot configuration are independently audited.
No performance result is inferred from this deliberately delayed workflow.

Eleven bus matrices per ABI preserve allowed notification/accessibility calls,
exact cross-connection ownership refusal for app UID993/desktop UID996 and five
explicit policy denials. Existing notification ownership is retained, not newly
implemented. Six isolation matrices and repeated/minimized/near-close/locked
restart, full-stop/runtime removal, intentional SIGKILL/lock-marker preservation,
wrong-password denial and successful unlock checks remain bounded regression
coverage. No general same-UID isolation, traffic confidentiality, complete login
manager/PAM lifetime or memory-safety certification.

Independent stopped-disk read-only checks cover encrypted state/user trees,
identity/credential hashes, GPT, slot roots/boot selection, update receipts,
normal/diagnostic boot configuration, removed QA paths/unit references, retained
native/config/kernel/driver/initrd identity and exact diagnostic appendix content.
Compiled external QA source/binary provenance is retained. Original screenshots
are reviewed, artifacts read completely twice/frozen, compiler shut down cleanly
and its container checked before acceptance. Local publication is read back.

Measurements: explicitly instrumented diagnostic user workflows, not ordinary
boot RAM. 2 CPUs/1GiB/no NIC/1024x768, raw HD2. ARM virt EFI/HVF/4KiB;
x86 Q35 BIOS/TCG. RAM=MemTotal-MemAvailable, three samples; CPU=six 30-second
quiet windows excluding idle/iowait. No build/audit/bulk read during accepted
target runtime; no cache dropping, deadline/budget increases or waivers.
Fixed gates: root no larger than M14.6; diagnostic RAM median<=M14.6+16MiB;
quiet CPU<=3%; external tools<=2MiB. No physical performance claim.

"""
for a,d in r['results'].items():
 s+=f"{a}: diagnostic idle median {d['idle_median_mib']:.3f} MiB; samples "+', '.join(f'{x:.3f}' for x in d['instrumented_idle_ram_mib'])+f"; max quiet CPU {max(d['quiet_cpu_percent']):.3f}%; compressed root {d['root_bytes']} bytes; delta vs M14.6 {d['root_growth_from_M14_6_bytes']} bytes.\n"
s+="\nRetained attempts: R1 failed ordinary boot due to inherited mandatory test-share mount; corrected. R2 harness evidence paths refused before target launch; stopped. R3 flag-boot maximize assertion failed because the new controller lacked the inherited readiness pause. R4 adds that pause; its signature controller missed final status after a legitimate pending=75 result. Worker refusal was correct, but R4 remains unaccepted. R5 requests explicit final status and reruns every case fresh against unchanged ARM payloads. Some R1 build/status records and its runtime-input manifest were overwritten by R2; original failed serial/controller evidence remains. No failed attempt is accepted.\n\nEvidence wording: the inherited per-case label \"signed candidate staged\" is appended when its asynchronous request starts; it does not mean the modified signature was accepted. Explicit failure markers, failed receipts, no B boot and zero B content are the refusal gates. See evidence-interpretation.json.\n\nNo new Windows/macOS/mobile, hardware or physical suspend qualification. Physical ARM64 pending; USB unchanged. Evidence: evidence/m14.7-r5/verified-results.json.\n"
Path('docs/M14.7-results.txt').write_text(s)
