from pathlib import Path
import json
E=Path('evidence/m15.1-r4');r=json.loads((E/'verified-results.json').read_text());assert r['status']=='M15.1 polished native skins verified'
s='''ZunoOS M15.1 — polished native interface and light/dark skins

Bounded development milestone verified on x86-64 and ARM64 in QEMU. Bulk outputs
on Macintosh HD2. Not an alpha deployment or production release. Physical ARM64
and current ThinkPad M14/M15 checks pending; USB unchanged.

Zuno Light/Zuno Dark now share explicit background/surface/raised/button/
selection/text/muted/accent/border tokens. Home has original vector icons and
rounded cards; topbar/dock, Files/System/Quick/Appearance and other pages share
surfaces and type hierarchy. Appearance shows a live-on-change static preview
and visible current selections. Calm/Purple wallpaper uses two static cubic
paths. No copied FlowOS assets; its topbar/dock/consistent light mode influenced
the direction: https://flowos.veloticstudios.com/ (reviewed 19 November 2026).

Settings/picker/notifications/lock use the same palette. App/picker read only a
one-byte volatile session colour capsule at /run/zuno-bus/appearance, mode0640,
owner996/group988. Existing bus service creates it; a fixed session write-path
exception permits only this file. No personal-directory/file permissions or app
runtime boundaries change. Nofollow/nonblocking regular-file/size/mode/owner/
group/link-count validation; bad/missing reads default dark, failed writes log.
Reads occur on redraw/focus and writes on scheme change/session start, with no
polling or new daemon. No general same-UID isolation claim.

Private .color-scheme and .appearance exact one-byte0600 preferences remain
authoritative, atomic and root-relative. Light/Purple survives an actual cold
reboot, with report/custom note reopening. Independent Dark/Calm case verifies
keyboard/pointer controls and no observer despite a bare QA flag. Existing hit
targets, keyboard bindings, accessibility semantics and security flows retained.

Both ABI full preflights and inherited tests pass. R1 ARM contrast preflight is
retained/rejected: light secondary text on selection was too faint. R2 darkens
that token; an additional static review rejected the pre-runtime R1 candidate
for its Audio accent fill. The R2 candidate used
selected-surface fill and verified actual full-volume bar contrast. No R1 target
QEMU workflow was launched. R2 first ARM boot then correctly refused the capsule
because its expected group mistakenly used the app UID993, not actual group988.
That run is rejected/retained; fresh R3 profiles and R4 SDK preflights independently
attest both accepted-root passwd/group tables, use UID993/GID988, and rerun all16
workflows without relaxing checks or budgets. Final R4 normal/secondary text >=4.5 against all five tested surfaces. All13
pages x2schemes x2wallpapers x2sizes render successfully; malformed/missing/
wrong-mode/owner/group/length/symlink/hardlink/FIFO/directory capsules refuse
safely. Existing System/report/pending/draft/file/Trash/search/recent/quick/
keyboard/panel/Rust and real partial-write cleanup tests remain gates.

Sixteen QEMU workflows (eight/ABI): ordinary save/cold/bare-flag and diagnostic
user/recovery/update/unhealthy-B fallback/signature-refusal. Native light/dark
window marker/capsule/persistence checks and original screenshot review plus
inherited PAM/file grants/runtime isolation/locked restart/crash/bus ownership/
update/refusal gates pass. Normal initrd has no automated observer/shares; QA
remains in separate diagnostic boot artifacts. Underlying System/report V1
contract retains its M14.10 profile deliberately; Rust code is unchanged.

Three /usr/lib C++ role paths, sample copy/two hash manifests intentionally
change. Eight other project ELFs, Rust controls, private compositor module,
kernel7.3.4-zuno-m12, signed drivers, normal initrd/updater/security policy remain
M14.10-identical except two explicit appearance overrides/default byte. Source
baseline archive/manifest verified: four changed C++ files, four new header/
config assets, 102 controlled inputs unchanged. No added font/webview/library,
blur surface/image cache/animation timer/background service. Existing allocator,
VM storage and resource limits retained.

Resource measurements are diagnostic user sessions after export/warmup, not
clean-boot RAM: 2CPU/1GiB/noNIC/1024x768/rawHD2; ARM virt EFI/HVF/4KiB, x86 Q35
BIOS/TCG. Three RAM samples, six quiet CPU windows. Fixed limits: <=M14.10+16MiB
RAM median, <=3%quiet CPU, <=256KiB root growth, <=64KiB native growth, external
QA tools<=2MiB/probe<=32KiB. W^X/NX/RELRO and4KiB LOAD alignment audited. No build/
audit/bulk hashing during runtime. No hardware/boot-speed benchmark claim.

Independent stopped-disk exact report/preferences/history/user/credential/
identity/GPT/slot/boot checks, signed payload/native/config/source audits,
reviewed screenshots, double artifact readbacks/freeze, clean compiler shutdown/
container check and verified local source/evidence archive precede closure.
Private signing keys excluded. All previous milestone profiles remain retained.

'''
for a,d in r['results'].items():s+=f"{a}: diagnostic idle median {d['idle_median_mib']:.3f}MiB; max quiet CPU {max(d['quiet_cpu_percent']):.3f}%; compressed root {d['root_bytes']}bytes; growth vs M14.10 {d['root_growth_from_M14_10_bytes']}bytes.\n"
s+='\nEvidence: evidence/m15.1-r4/verified-results.json and reproduction.\nOpen: alpha packaging/fresh credentials/trust, full ordinary A-side installation, full login lifecycle, physical ARM64/current ThinkPad and production release. Windows/macOS/mobile compatibility not newly qualified. USB unchanged.\n'
Path('docs/M15.1-results.txt').write_text(s)
