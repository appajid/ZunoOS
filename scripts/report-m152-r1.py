from pathlib import Path
import json
E=Path('evidence/m15.2-r1');r=json.loads((E/'verified-results.json').read_text());assert r['status']=='M15.2 native keyboard navigation verified'
s='''ZunoOS M15.2 — verified native keyboard-navigation follow-up

Bounded desktop increment verified in x86-64 and ARM64 QEMU. This follows the
locally approved M15.1 interface work; it does not claim the historic roadmap's
future phone/telephony milestone. Physical ARM64 and current ThinkPad testing
remain pending. USB unchanged. No Alpha/Beta/production deployment approval.

Two fixes:
Shift+Tab now traverses the compact Keyboard Settings list in reverse, including
wrapping between its first language and General Settings. Previously it moved
forward. The General Settings control now has a visible two-pixel accent focus
outline, instead of only an accessibility focus record. Home/End/arrows, forward
Tab, Escape, Enter, language selection and window controls remain available.
The Settings process forwards the effective Shift modifier to its pane. No new
background service, package, asset, font, input protocol or Rust change.

Implementation/negative proof:
Only hardware-native/keyboard-pane.hpp and one modifier-forwarding expression
in session.cpp changed. Current full C++ roles rebuilt in fresh native SDKs;
all inherited native preflights and cached Rust tests passed. The unchanged
Rust release remains bound to its actual M15.1 R8 source/binary. Old accepted
headers reproduce both navigation and focus-rendering failures on each ABI;
new headers pass. Cairo tests compare actual General-button pixels and focus
contrast>=3 at800x600,800x680,1024x768 in both schemes. Actual QEMU desktop output
is1024x768; Settings is restored800x680 or maximized1024x768. Smaller native
rendering tests do not establish a smaller supported desktop output.

Six successful QEMU workflows, three perABI:
ordinary native navigation/save; cold persistence on that same ordinary disk;
full inherited diagnostic user/lifecycle/isolation/bus/System/report/resource.
Ordinary runs attach no QA shares and execute no privileged test agent. Real
Wayland Shift+Tab, seven-control forward/reverse cycles, visible General focus,
General activation, Tamil/US selections, both schemes/window sizes, private
note/report persistence, file grants and PAM denial/unlock passed. Diagnostic
crash/restart, locked runtime cleanup, permission/notification ownership,
System snapshots, no idle polling and settled resource gates also passed.

The first ARM ordinary controller sent K after an inactive first configure,
before Settings received keyboard focus. Screenshot/log retained separately;
that pilot is unaccepted. Fresh r2 ordinary clones require a fresh activated=1
configure before typing. Product binaries were unchanged for that correction.
See controller-r2-review.json and M15.2-reproduction.txt. No OS focus fix is
inferred from the controller correction. Compose/maps/input module retain the
exact M15.1-qualified bytes; M15.2 does not claim a new Compose typing workflow.

Independent stopped-disk audits verify exact user/report/preferences/history,
credentials/identity, primary/backup GPT, slots and GRUB/normal-initrd versus
explicit diagnostic observer. Full root path/mode/owner/symlink comparison and
bounded concatenated unchanged-file byte checks allow only four native role
copies and their two manifest hashes to change. Kernel7.3.4-zuno-m12, initrd,
modules, assets, packages, Rust services and policies remain byte-identical.
Compiled-source/native identity, ELF4KiB/WX/NX/RELRO and source hashes passed.
Actual screenshots reviewed. Complete artifact readback/freeze and clean compiler
rootRO/container checks passed. Publication is verified separately per archive
member and checksum; private signing keys are excluded.

Resource scope and fixed limits:
2CPU/1GiB/noNIC/1024x768/rawHD2. ARMvirt EFI/HVF; x86Q35 BIOS/TCG. Three diagnostic
RAM samples and six quietCPU windows after warm caches, same procedure asM15.1.
Limits vsM15.1: medianRAM+8MiB; maxquietCPU3%; native+16KiB; root+64KiB. No new
boot-speed, physical performance, suspend, Windows/macOS/mobile or signed-update
qualification. Baseline limitations in M15.1 remain; fixture credentials/trust
are developmental. System report's M14.10/v1 labels are inherited test identifiers.

'''
for a,d in r['results'].items():s+=f"{a}: median idle RAM {d['idle_median_mib']:.3f}MiB; max quiet CPU {max(d['quiet_cpu_percent']):.3f}%; native {d['native_bytes']:,}bytes (change {d['native_growth_bytes']:+,}); root {d['root_bytes']:,}bytes (change {d['root_growth_bytes']:+,}).\n"
s+='\nEvidence: evidence/m15.2-r1/verified-results.json; reproduction: M15.2-reproduction.txt.\n'
Path('docs/M15.2-results.txt').write_text(s)
