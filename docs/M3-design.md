# M3 graphics session design

Scope: a native Wayland surface, physical-protocol keyboard/pointer input via
QEMU virtual devices, clean logout and failure containment, on amd64 and arm64.
This is a local graphics preview, not a desktop release or an authenticated login
manager. The dedicated `zuno` account is locked and has no interactive shell.

## Implementation

- Upstream Weston runs DRM/KMS with Pixman software rendering. Its kiosk shell
  hosts one first-party `org.zunoos.session` surface. Neither Xwayland nor a full
  desktop environment is enabled. Upstream package dependencies remain intact.
- A small C++20 client uses Wayland xdg-shell, Cairo text/drawing and the supplied
  ZunoOS symbol. It renders on changes, not on a frame timer, and blocks in
  Wayland dispatch while idle. Shared-memory buffers are reused only after the
  compositor releases them. Fixed-resolution tests require at most two surface
  buffers plus a small immutable cursor buffer. The defensive maximum is four
  surface buffers across resize generations, each bounded by 1920 x 1200 x 4.
- `seatd` holds privileged seat access. Weston and the client run as the locked
  unprivileged `zuno` user. A systemd service applies `NoNewPrivileges`, a read-only
  system filesystem, protected home directories and a private temporary directory.
  A private writable cache directory permits Fontconfig caching without opening
  the rest of the system for writes. QEMU-specific udev aliases and device units
  order startup after the GPU, USB keyboard and tablet are available. This is a
  hardware profile, not a generic physical-device selection policy.
  Seat access remains sensitive; this is not a hostile-application sandbox.
- Weston watches the autolaunched client. Normal client exit ends the compositor;
  systemd stops the session cgroup and removes its private runtime directory.
  Automatic restart is disabled so logout cannot become a respawn loop. A later
  login/session manager can start a new session explicitly.
- Rust remains the dependency-free host verifier. Shell and Python are build and
  test glue. First-party production graphics code is C++; generated Wayland C
  bindings and Debian dependencies retain upstream languages/licences.

The earlier architecture proposed evaluating a Rust compositor. M3 uses Weston
as the initial feasibility baseline: implementing another compositor before input,
presentation and session teardown are verified would enlarge this milestone.
The Wayland client boundary keeps a later compositor evaluation possible. This
does not accept a custom compositor, Qt integration, accessibility or mobile UI.

## Resource and validation contract

Both targets use 2 virtual CPUs, 1024 MiB RAM, virtio GPU, USB keyboard/tablet,
1024 x 768 scanout, no guest networking, direct kernel/initramfs and QEMU TCG.
No physical Intel/ARM comparison or GPU-accelerated performance claim follows.
Compiler roots are independent of runtime roots, and builds pin Debian's existing
snapshot. No development headers or compiler are installed in the runtime image.

Acceptance requires a non-root client/compositor, one idle surface draw, a frame
callback and nonblank screenshot, 60 seconds of settling, three RAM/CPU snapshots
at least five seconds apart with at most 5 MiB within-run RAM variation, actual
keyboard/pointer changes visible in screenshots, repeated buffer reuse, clean
logout without residual client/compositor/socket, and explicit failure cleanup.
Three additional RAM/CPU snapshots follow 21 input actions and ten seconds of
settling. The post-input RAM increase may not exceed 16 MiB. Each phase requires
at least 95 percent idle plus I/O-wait ticks, at most 500 MiB estimated RAM and
at most 5 MiB within-phase variation. The post-baseline readable-process PSS sum
may not exceed 250 MiB. These are prototype gates, not full-desktop guarantees.
PSS scans and injected input happen after RAM collection. Normal logout is tested
by pointer, Escape and Tab/Enter. A separate forced compositor failure must clean
the session cgroup and socket; it is expected to produce a failed service result.

The surface currently supports 640 x 600 through 1920 x 1200 geometry, with only
1024 x 768 accepted in the repeated QEMU cohort. Other resolutions are not
accepted simply because they fit the allocation bounds.

Input here means navigation controls using Linux evdev key codes, not text entry,
keyboard layouts, compose/IME, clipboard or drag/drop. Touch, rotation, suspend,
multiple displays, screen readers, authenticated session selection, application
launching, Windows compatibility and physical GPU drivers are later gates.

## Primary references

- [Weston standalone DRM, Pixman and seat management](https://wayland.pages.freedesktop.org/weston/toc/running-weston.html)
- [Weston kiosk shell](https://wayland.pages.freedesktop.org/weston/toc/kiosk-shell.html)
- [Wayland core protocol: frame callbacks and buffer release](https://wayland.freedesktop.org/docs/html/apa.html)

These references guide the design; verified results and exact installed versions
must come from local M3 evidence, not the latest upstream documentation.
