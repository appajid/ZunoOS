from pathlib import Path
import json
E=Path('evidence/m15.1-r6');r=json.loads((E/'verified-results.json').read_text());assert r['status']=='M15.1 polished native skins verified'
s='''ZunoOS M15.1 — integrated native desktop qualification

Bounded development milestone verified on x86-64 and ARM64 in QEMU. Canonical
profiles: Macintosh HD2/ZunoOS/build/m151-r6-{arm64,amd64}, matching stages.
Physical ARM64 and current ThinkPad testing remain pending. USB unchanged.
This result is not Alpha/Beta deployment approval or a production release.

Integrated interface:
Simple wallpaper-led Home, colourful vector icons, top-left File menu and
function entries, static semi-transparent glossy dock, top-right network,
Bluetooth status and keyboard icons, clock/lock and one-click light/dark.
Native Settings/picker/notifications/lock share the palette. FlowOS informed
the calm menu-bar/dock hierarchy; no copied FlowOS code/assets or compatibility
claim. Bluetooth is explicitly unconfigured; pairing is not implemented.

Ten supplied wallpaper choices use bounded 1280x720 JPEGs and 160x90 thumbnails,
with a single full image cached, not ten full-size resident images. Original
supplied images are preserved separately on HD2. The wallpaper choice is private
and persists across reboot; dimming is an independent existing preference.

System Settings > Keyboard has a small six-row selection list. The keyboard
icon opens a compact anchored menu over the active page, with a current-layout
checkmark and Keyboard Settings entry. No fullscreen language-button page.
English (US) primary; Hindi, Telugu, Tamil, Kannada and Malayalam InScript.
Physical layouts, not phonetic transliteration or mobile on-screen keyboards.
UTF-8 text uses existing Pango/HarfBuzz/XKB plus five licensed regular Noto fonts.
The additional custom Telugu source remains future work.

Boundaries and implementation:
C++ native roles share tokens/rendering and keep existing Rust controls/updater.
One byte of volatile light/dark state in the existing session-bus runtime
folder is readable by app UID993/group988; personal files stay UID996/private.
A narrow typed Get/Select interface in the existing launcher mediates Settings
input changes; three explicit bus permissions added, separate connection from
Notifications. The compositor's private keyboard socket stays owner-only and
rejects other UIDs. No new resident service or runtime package. Pinned private
Weston14 ABI requires rebuild/requalification on compositor upgrades.
No widened personal-directory or app runtime access. Lock password decoding
uses English (US) independently of the chosen note layout. Existing login/
same-UID isolation limitations remain; no general security certification.

Verification:
Both ABI strict complete C++ and Rust preflights; inherited Files/search/Trash/
recent/quick/panels/System/report/pending/partial-write tests; actual rendered
contrast and capsule malformed/owner/group/mode/symlink/FIFO/hardlink tests;
15 reachable desktop pages x2 schemes x2 dimming states x2 sizes; compact menu/
Settings draft-focus and minimum-height rendering; all six XKB maps and Indic
shaping/English lock decoding. The current input module passes fresh headless protocol/lifecycle tests on both
ABIs; other input frontend sources retain exact prior feature identity except
the explicitly recorded gallery-only drawing/hit change.

Eighteen fresh QEMU workflows, nine per ABI: ordinary save, cold persistence,
bare QA flag without observer, diagnostic user/lifecycle/isolation/bus/report/
GUI/resource session, recovery, signed update, unhealthy-B fallback, and rejected
signature, plus an ordinary 1024x768 gallery/Compose workflow. Ordinary roots/initrd attach no QA shares and execute no automated
observer; diagnostic tools remain in explicitly separate artifacts. Actual
wallpaper library and compact menu/Settings interactions run in ordinary tests.
PAM denial/unlock, private file grants, runtime crash/restart, notifications,
source identity, signed update/fallback/refusal and state persistence remain gates.

Two defects were corrected before acceptance. Fixed-size gallery rows overlapped
status/dock at 800x680; adaptive rows now share geometry with pointer/a11y bounds,
with native raster exclusion/edge/gap/arrow tests down to 800x680; both-ABI QEMU gallery checks use the supported 1024x768 desktop minimum. The 800x680 Settings window is separately tested. The retained smaller-desktop pilot was rejected by the existing 1024x768 shell minimum; it is not a supported-resolution pass. The
English map dropped inherited right-Alt Compose; restoring it only for English
preserves Indic AltGr. The new actual-module rule test fails on the old code,
passes on both fixed builds, and real QEMU typing saves/reopens exact UTF-8 é.
Independent encrypted-state audits verify those bytes. R5 remains unaccepted
and retained despite its eight successful ARM workflows; no R5 x86 target ran.
Rust source/binary is unchanged: the R8 release build is bound by source/hash,
with cached native Cargo tests repeated in R9; new native C++ is fully rebuilt.

Stopped-disk audits check exact notes/reports/history/preferences, credential/
identity preservation, GPT/slots/GRUB, all signed roots, modules, fonts/licenses,
wallpapers, packages, policy and native/source identities. Kernel7.3.4-zuno-m12,
normal initrd, drivers, Rust controls/updater and existing compositor teardown
module remain unchanged; native C++ roles and input module are explicit changes
relative to M14.10. Actual screenshots reviewed. Double complete artifact reads,
immutable freeze, clean compiler shutdown/container check and per-member local
source/evidence publication readback precede acceptance. No private signing keys
are included. All prior accepted and rejected candidates remain preserved.

Footprint and measured resources:
2CPU/1GiB/noNIC/1024x768/rawHD2. ARM virt EFI/HVF/4KiB; x86 Q35 BIOS/TCG.
Three diagnostic RAM samples and six quiet CPU windows after warmup/export.
Fixed gates: RAM median <=M14.10+16MiB; max quiet CPU<=3%; native growth<=64KiB;
QA probe<=32KiB; external tools<=2MiB; ARM LOAD4KiB/W^X/NX/RELRO. The inherited
R4 gate reserves <=4MiB+256KiB compressed root growth over M14.10 for supplied
assets. Earlier plan prose's 256KiB total predates wallpaper/font additions.
Actual total and incremental growth are reported below. No concurrent build,
audit or bulk hashing during target runtime. No new clean-boot, boot-speed,
physical suspend or hardware benchmark claim. Reusing libraries is not zero RAM.

'''
for a,d in r['results'].items():
 base=Path(f'build/m151-compact-v3-{a}/root-v1.squashfs').stat().st_size
 s+=f"{a}: idle median {d['idle_median_mib']:.3f} MiB; max quiet CPU {max(d['quiet_cpu_percent']):.3f}%; compressed root {d['root_bytes']:,} bytes; growth vs M14.10 {d['root_growth_from_M14_10_bytes']:,} bytes; change vs verified compact-input feature {d['root_bytes']-base:,} bytes.\n"
s+='''
Open: physical ARM64/current ThinkPad; Alpha/Beta packaging and fresh credentials/
trust; production approval; full ordinary A-side installation/login lifecycle.
Windows/macOS/mobile compatibility is not newly qualified by M15.1.
Evidence: evidence/m15.1-r6/verified-results.json and M15.1-r6-reproduction.txt.
'''
Path('docs/M15.1-results.txt').write_text(s)
