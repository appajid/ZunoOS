# ZunoOS M5 application contract

M5 implements the approved manifest and lifecycle prototype on x86-64 and ARM64.
It retains Debian, Weston/Pixman, C++20, Rust and existing libraries. No new runtime
package is planned. This is one fixed application contract, not an app store or
complete hostile-code sandbox.

## Contract version 1

A newline-delimited ASCII manifest is limited to 4096 bytes, exactly seven unique
fields and no extensions. Fields are schema=1, id=org.zunoos.Settings, version=1,
architecture=amd64 or arm64, executable=zuno-settings,
permission=file.open.readonly and a lowercase 64-digit sha256. Unknown, duplicate,
missing, invalid architecture, unsupported permission and traversal values fail.
The prototype accepts only this named app and version. Broader IDs, upgrades,
signing, dependency resolution and distribution are later work.

Root installs from a root-owned regular, non-symlink payload into a staging
folder, checks the copied bytes against the manifest, syncs, then atomically
renames to /opt/zuno/apps/org.zunoos.Settings/1. Group/other writable files are
rejected. Launch rechecks the installed digest. Reinstall is idempotent only for
the identical manifest and valid installed bytes. Interrupted staging directories
are inert; automated garbage collection and power-cut testing are not included.
The checksum checks integrity, not publisher authenticity. Root is trusted.

The Rust manager invokes fixed systemd units through argv, with no shell. The app
runs as locked UID 993, separate from compositor/picker UID 996 and platform
service UID 995. Restore stops an existing instance and launches a new one. A
small atomically saved open counter survives stop/restore. Document descriptors
and approvals do not survive; reopening requires a new picker action.

## Trusted file picker and grant

The app requests OPEN 1 on an AF_UNIX stream socket. The Rust broker reads kernel
SO_PEERCRED. Only UID 993 can request; only trusted desktop UID 996 can approve or
cancel. The picker is a separate C++ process, launched only for a request. This
prototype lists one curated file, welcome.txt; it is not an arbitrary filesystem
browser. The UI identifies itself as a trusted read-only picker.

The broker accepts one outstanding request, bounds request size to 128 bytes,
read/write waits to 250 ms and selection to 30 seconds. It polls rather than
spinning when idle, and revokes a pending request on app disconnect. A selected
root-owned regular file is opened O_NOFOLLOW, size-limited to 64 KiB and passed
read-only with SCM_RIGHTS. The app verifies the received descriptor type/count,
file type, size and access mode, reads at most 80 printable display bytes, then
closes it. Cancel never supplies a descriptor. Unrequested paths and protocol
versions are denied. Broker/picker process restart UX and hostile-wire fuzzing
remain future work.

The app's systemd mount namespace hides /var/lib/zuno-documents, while read-only
system protection, no capabilities, private devices/tmp and protected homes limit
its reach. Read attempts by path to the selected file, private.txt and a symlink
must fail even after a successful descriptor grant. Writing the granted descriptor
must fail. Other public runtime files remain readable; this is a scoped document
boundary, not comprehensive filesystem or Wayland client isolation. The root
broker and desktop/picker identity are trusted. Same-UID adversaries, session
compromise, accessibility, arbitrary filenames, text input and mobile are later
gates. Socket permission alone is not the authorization boundary.

## Verification gates set before measured tests

Use the M4 virtual-device profile on both architectures: QEMU TCG, 2 vCPUs,
1024 MiB guest RAM, 1024 by 768, virtio graphics/block, USB keyboard/tablet, no
network, direct kernel/initramfs and snapshot disks. Use fresh images with ext4
checks, immutable input/binary fingerprints and native ELF/dependency audits.

A full boot must verify installation and idempotence, denial of lifecycle calls
from an unrelated UID, eight unauthorized/version/path/approval probes, real picker
approval and cancel, read-only descriptor access, three direct-path denials per
opened document, state restoration in a new process, pending-request revocation,
three additional stop/restore cleanup cycles, another approved open and clean
logout. Both ordinary boots without the verification flag and verification boots
must be checked. Pilot attempts are excluded from final statistics.

For the final sequential cohort, run an excluded warm-up and three measured boots
per architecture, alternating targets. Collect three samples five seconds apart
after 60 seconds settled idle, then after 10-second warm and recovery waits.
Preset gates: OS RAM estimate <=500 MiB; within-window range <=5 MiB; warm/recovery
increase <=20 MiB; idle plus I/O-wait CPU >=95 percent; broker PSS <=8 MiB; sample
app PSS <=24 MiB; one thread per first-party process; <=2 SHM buffers per surface.
Document executable sizes and runtime package deltas. Require closed-log hashes,
raw-data reanalysis, scanout checks, and audit negative controls. No physical-device
performance claim follows from this emulator cohort.

Reference: systemd filesystem namespace controls
https://www.freedesktop.org/software/systemd/man/257/systemd.exec.html

## Portability checks

Linux open flags are not assumed identical across targets. The no-follow flag is
0x8000 on aarch64 and 0x20000 on x86-64, verified against each compiler root's
fcntl.h. A Linux unit test opens a regular file and requires ELOOP for its symlink
on each architecture. Both targets are little-endian LP64; the small SCM_RIGHTS
FFI layout is scoped to these targets, not a portable Unix ABI claim.
