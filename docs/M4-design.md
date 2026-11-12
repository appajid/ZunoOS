# M4 native app and IPC design

M4 adds a C++20 native Settings app and a separate Rust preference service to the
verified Wayland foundation. This is a local API and session prototype. It does
not accept durable settings storage, system-wide reduced-motion behavior, a full
desktop, Windows compatibility or mobile hardware.

## Contract and process boundary

The system bus carries `org.zunoos.Platform1` at `/org/zunoos/Platform1`.
`platform/org.zunoos.Platform1.xml` is the versioned public contract.

| Method | Input signature | Output signature | Meaning |
|---|---|---|---|
| Ping | empty | u | Protocol version 1 |
| GetState | empty | tub | Instance epoch, revision, reduced-motion preference |
| SetReducedMotion | btu | tub | Value, expected epoch/revision; authoritative resulting state |
| Introspect | empty | s | XML description on the standard introspection interface |

The Rust service owns state. Each process instance obtains a nonzero random
64-bit epoch. A stale epoch or revision rejects a write before mutation. Same-value
writes are idempotent; revision overflow rejects a change. Service restart resets
this deliberately ephemeral preference and obtains a new epoch. Neither process
uses a native cross-language struct ABI across IPC.

Weston and the C++ app run as `zuno`; the service runs as the separate locked
`zuno-platform` account. D-Bus policy permits the desktop user to call the service
and permits only the service account among unprivileged users to own its name.
A separate locked `zuno-denied` identity tests authorization, including addressing
by the service's unique bus name. Root remains trusted for administration/tests.

The service uses the existing libdbus C ABI through a small Rust FFI bridge and
has no third-party Rust crates. It blocks waiting for messages when idle. The app
integrates Wayland and D-Bus file descriptors in one poll loop without a worker
thread or permanent polling timer. One IPC call may be pending at a time, with a
250 ms deadline. Timeouts mean the write outcome is unknown: retry reads state,
rather than automatically repeating a mutation. Conflicts and changed epochs
also cause a read, not an automatic rewrite.

## Resource and acceptance gates

Both targets use the M3 virtual-device profile: TCG, two vCPUs, 1024 MiB RAM,
1024 x 768, direct kernel/initramfs, virtio display/block, USB keyboard/tablet and
no guest network. Compiler roots are separate from runtime images. Existing
Debian libraries are reused; no SDK/compiler is installed in the OS image.

The service has a 32 MiB cgroup ceiling and four-task limit. Verification requires
at most 8 MiB service PSS, at most 2 MiB service PSS growth after 1000 sequential
GetState round trips, p95 round-trip latency at most 50 ms in this emulator,
whole-system RAM estimate at most 500 MiB, at least 95 percent idle plus I/O-wait
CPU ticks, at most 5 MiB variation per RAM window, and at most 16 MiB growth across
initial, warm and recovery phases. These are prototype gates, not release claims.

Each measured boot must pass native positive/negative protocol checks, an actual
unauthorized Unix-identity test, visible GUI state changes, stale-write recovery,
a paused-service timeout while the GUI still redraws, reconciliation of a late
write, a service crash/restart with a new epoch, and clean application logout.
Three normal boots per target use pointer, Escape and Tab/Enter logout. Excluded
warm-ups precede the measured cohort. RAM windows have three samples five seconds
apart, after 60 seconds initially and ten seconds after interaction/recovery.

The diagnostic native CLI and root evidence collector are development-fixture
components included in the measured footprint. Fault injection is enabled only
by an explicit `zuno.m4=verify` kernel argument. Ordinary preview boots disable the
collector. Broker reconnection is not implemented; a bus restart requires a session restart.
Arbitrary malformed-wire fuzzing, broker restart validation, long-duration leak
freedom, persistence and generic device policies are not accepted by this gate.

## Primary references

- [D-Bus connection and asynchronous-call API](https://dbus.freedesktop.org/doc/api/html/group__DBusConnection.html)
- [D-Bus typed message API](https://dbus.freedesktop.org/doc/api/html/group__DBusMessage.html)

These guide implementation; actual versions, behavior and resource claims must
be established by local build, boot and IPC evidence on both architectures.
