# ZunoOS M6 shell increment

M6 implements the approved launcher, window controls and Settings entry point.
The runtime remains pinned minimal Debian with native C++20 and Rust, no new
Debian packages and no external Rust crates. It supports the existing x86-64
and ARM64 QEMU virtual-device profiles; physical/mobile devices remain unverified.

## Desktop model

Weston 14 desktop-shell replaces kiosk-shell, with Pixman, one workspace,
animations disabled and no Xwayland. The unused stock input-method helper is
explicitly disabled with an empty input-method path; text input/IME is a later gate. A first-party C++ shell client provides a
static background and a native launcher window. The privileged desktop-shell
protocol is bound only on the client connection spawned by Weston. A separate
unprivileged connection must be denied even with the same Unix desktop UID.
The vendored protocol and upstream license are retained in desktop-native.

The launcher has Settings and Close Settings entries, navigable by Tab and
Enter/Space or pointer. It sends bounded asynchronous LAUNCH 1 / STOP 1 requests
to the Rust broker. Only trusted desktop UID 996 is authorized; app UID 993 and
unrelated UID 994 are denied. Requests invoke fixed systemd units without a shell.
Opening Settings restarts the installed sample to bring it forward; this is a
single-app prototype, not a general running-window activation API. Saved private
app state survives, while document permissions require fresh approval.

Settings exposes minimize, maximize/restore and close controls, title-bar drag
and bottom-right resize. F10 maximizes/restores, M minimizes, Alt Tab uses Weston's
switcher to restore/switch windows, and Escape closes Settings. Closing Settings
leaves the launcher, compositor and services alive. The launcher itself remains
available; Escape does not log out the desktop. Authenticated login, locking,
multiple displays, accessibility and a complete taskbar remain later work.

Normal geometry is remembered before maximize so a compositor configure with
zero suggested restore dimensions does not leave the app maximized. Allocations
are bounded to 1920 by 1200, with minimum 640 by 600 for Settings and 640 by 420
for the launcher. Normal configure suggestions below the declared minimum are
clamped by the client, including when the compositor ignores min_size. Buffers are retired after release and event loops block when
idle. The background uses one fixed immutable 1024 by 768 SHM buffer. This
prototype is explicitly one virtual output; it does not claim adaptive mobile UI.

The Settings sample retains M4 typed service IPC and M5 read-only file grants.
The broker/picker and desktop identity are trusted. M5's scoped document namespace
and UID separation remain; this is not a comprehensive hostile-app sandbox.
The M6 broker checks request expiry independently of listener readiness so traffic
cannot indefinitely starve the configured selection timeout. Broker restart UX,
full wire fuzzing, durable preferences and system-wide animation effects remain
unverified.

## Verification gates fixed before the final cohort

Use QEMU TCG on both targets, 2 vCPUs, 1024 MiB, 1024 by 768, virtio GPU/block,
USB keyboard/tablet, no network and snapshot disks. Fresh images must pass ext4,
native ELF/dependency, account, source/configuration and checksum audits.

Each full boot verifies four lifecycle denials (LAUNCH/STOP from UIDs 993/994),
privileged-shell-role denial from an untrusted connection, inherited M4 protocol
and authorization diagnostics, and a real keyboard workflow: launcher to Settings,
maximize, acknowledge a preference write, restore geometry, minimize, Alt Tab
restore of the same process, reopen the trusted file picker, approve one file,
close Settings, relaunch it with the saved counter and acknowledge another write.
Pointer checks move and resize a real window and close the final instance. The
launcher Stop entry must acknowledge success after final cleanup. Logs and
scanouts must prove visible state, focus and geometry transitions. Test injection
requires zuno.m6=verify and is disabled in ordinary preview boots.

After ordinary boots and excluded warm-ups, run three measured boots per target,
alternating architectures sequentially with the builder off. Collect three
RAM/CPU samples five seconds apart after 60-second initial and ten-second warm
and recovery waits. Initial samples contain the launcher without Settings; warm
and recovery samples include Settings. Report comparison with accepted M3
baseline as an observed cross-cohort delta, not an isolated causal overhead.

Preset gates: OS RAM estimate <=500 MiB, within-phase range <=5 MiB,
warm/recovery increase <=32 MiB, idle plus I/O-wait CPU >=95 percent,
launcher/app PSS <=32 MiB each, broker PSS <=8 MiB, one thread per first-party
process, and <=4 bounded SHM window buffers plus one fixed background buffer.
Publish native executable sizes and exact runtime package comparison. Require
closed-log and pixel hashes, independent raw-data reanalysis and negative audit
controls before marking M6 accepted. Transient picker/switcher peak memory and
physical-device latency are not measured by settled windows.
