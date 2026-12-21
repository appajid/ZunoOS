# M11 Windows compatibility expansion

M11 follows the approved milestone roadmap: grow the Windows app/version list,
separately test native Windows ARM64 code and one translation candidate, and
report unsupported paths. Physical ARM64 remains pending. No physical USB write.
All bulk profiles, optional layers and caches use verified Macintosh HD2; the
retained compiler uses its documented internal SSD exception. Preserve M10 masters.

Pin Notepad++ 8.9.9.1 official minimalist portable x64 and ARM64 bundles against
the vendor checksum manifest and independently inspect PE machine fields. This
qualifies portable preparation/removal, not the vendor installer/uninstaller.
Try pinned Debian Wine 10 native Wayland first, no Xwayland/Mono/Gecko/DXVK,
no application network, no root Windows execution, private prefixes/workspaces,
no Z drive and no access to native private documents. Keep dependencies optional.
First-party runtime code remains Rust/C++; shell/Python are test/build glue.

Native paths require two fresh-prefix GUI runs per target where executable,
actual keyboard text entry/save/close/reopen, exact UTF-8 bytes, prefix removal
preserving user documents, denied private paths and zero compatibility processes
after stop. Independently audit stopped disk state, packages and binaries.
Retain failures and distinguish upstream incompatibility from our implementation
bugs. No failed path is labelled supported. A desktop regression and idle
measurements on both architectures are mandatory even if an app path fails.

Separately evaluate QEMU linux-user x86-64 plus existing Wine 10 with 7-Zip 26.06
x64 on ARM64. Require real x64 PE execution and archive round-trip bytes to claim
CLI translation; GUI/general app translation remains unsupported unless actually
exercised. Keep the optional x64 sysroot and translator out of default desktop
images. Bound attempts and preserve diagnostic output; do not silently switch
translation candidates to obtain a pass.

Budgets declared before results: own desktop growth <=16 KiB versus M10.10;
new stripped Rust runtime <=512 KiB; minimal app payload <=20 MiB per target;
optional ARM native Wine installed additions <=800 MiB. Whole-guest ordinary
idle growth <=32 MiB, idle CPU <=3%, 90-note search <=500 ms. Native Wine app
whole-guest used RAM <=650 MiB, aggregate compatibility PSS <=256 MiB, idle CPU
<=5%, no compatibility processes after stop. The earlier 128 MiB Wine PSS
optimization target remains separate and open if unmet. Translation evaluation
cap: 768 MiB cgroup, 180-second commands, <=1 GiB occupied optional layer; report
any failed target without calling it production-ready. No minimum assigned RAM,
physical boot-speed or broad Windows/Mac compatibility claim.

Publish exact versions, source/download identities, per-path support matrix,
functional and resource results, rejected pilots, independent data audits,
artifact readback and a source/evidence archive. No release date commitment.

Test execution adjustment (budgets unchanged): simultaneous HD2 random writes
caused setup deadlines and long audit exports. Further editor qualification
runs execute one at a time with temporary SSD writable overlays under
/private/tmp/zuno-m11-active, against unchanged HD2 masters. After clean stop,
copy the overlays to HD2, compare complete container SHA-256 and run qemu-img
check. Keep original absolute backing paths. This follows docs/storage.md's
verified SSD working-copy allowance. Record the storage location with every
performance observation; do not claim physical boot performance or silently
increase the 180-second setup deadline. Initial contended pilots remain rejected.

CPU sampling correction, budgets unchanged: APP_RESOURCES discovers processes
and reads PSS and therefore must not run inside an idle CPU interval. APP_IDLE
uses shell reads of the first /proc/stat line, sleeps 30 seconds without
printing/scanning, then captures the second line and logs both afterwards.
Take two fixed windows after a 30-second settling period and a five-second gap.
Keep the original instrumented observations as unaccepted CPU qualification;
record full memory/PSS snapshots separately. The 5 ms timer experiment remains
separate from the default profile and is not adopted based on its observations.
