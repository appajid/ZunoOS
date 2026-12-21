ZunoOS single-account console provisioning tool

This C++ tool runs in the curated Linux offline installer environment as root.
It is not a macOS executable, graphical wizard or physical-device installer.
Install the matching native zuno-provision and zuno-install into /usr/bin in that
environment. The retained environment must contain the existing GRUB, loop,
cryptsetup, e2fsprogs, tar, coreutils and chpasswd tools used by the Rust installer.
Use only the supported fresh regular-file template for the matching architecture.

A trusted operator must supply a root-owned non-writable-by-others
/etc/zunoos/install-source.pin containing exactly:
ARCH SHA256
with a final newline. ARCH is arm64 or amd64; SHA256 is the independently trusted
64-character lower-case template digest. Do not treat a digest supplied by an
untrusted source as distribution signing or verified boot.

Invoke interactively:
zuno-provision /absolute/template.img /absolute/NEW.img ARCH SHA256 --create-new-image

Append --desktop-storage to provision a 6656 MiB encrypted partition for
application runtimes and user files. The default provides 512 MiB. The
respective image sizes are 8900 MiB and 2756 MiB. Header recovery uses the
binding created for that specific installed image.

The new destination must not exist, and its parent must be canonical/available.
Physical block devices and existing/symlink destinations are refused. It creates a new image file on the chosen filesystem; it does not format a
physical disk. The operator must
have sufficient space and keep the source immutable during installation.

Choose and confirm three DIFFERENT credentials: disk unlock, recovery, desktop
password. Each uses 16..128 printable English keyboard bytes in this frontend.
No default is supplied. Do not enter personal credentials into automated tests.
Input is hidden. EOF or handled interrupt cancels entry and restores terminal
settings. Invalid/mismatched/reused input stops before destination creation.
After entry the tool invokes the low-level installer with anonymous descriptors;
no password belongs on the command line or in an environment variable.

On success the image and a PRIVATE NEW.luks-header backup exist. Preserve the
recovery credential/header backup separately and privately. Do not include them
in public source/evidence archives. On an interrupted/failed installation, retain
and identify the partial output; do not boot it as a completed installation or
retry by overwriting it. A fresh target path is required for each attempt.

The installed desktop uses the single fixed internal ZunoOS account. This tool
creates its credentials; it does not create arbitrary usernames, add users or
change an existing live login's password. The normal desktop receives no new
setup daemon or runtime package. Read docs/A2.4-provisioning-contract.txt and the
verified report for qualification scope, failed pilots and remaining release gates.

A3.2 publication contract
Work is created as NEW.img.partial, mode 0600. NEW.img is linked atomically from
the held completed inode only after clean state/map/loop completion and sync.
Existing final/partial/header artifacts are refused; none is overwritten.
The filesystem must support held-inode Linux linkat and directory sync; failures
are reported rather than falling back to replacing a pathname. A directory-sync
or cleanup failure after the atomic link may leave a complete final image to
inspect even though the command reports failure. Do not treat a filename alone
as a verified success receipt. Publication is not production signing/verified boot.
Never boot, rename, resume or overwrite a retained .partial manually. A late
partial can contain an internally complete filesystem; .partial means unpublished,
not a guarantee that deliberately forcing it to boot will always be refused.
Retry on a genuinely new target name after verifying the source/package pin.

Space preflight: the console refuses a filesystem with less than the image
size plus 32 MiB available before asking for credentials. The backend checks
space independently before hashing or consuming secrets. Space can change
after a check; write failures retain private partial work and refuse reuse.
