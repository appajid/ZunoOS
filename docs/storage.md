# Local storage layout

Macintosh HD2 is the selected USB-connected APFS data disk. Local identity and
paths are in ignored `config/storage.local.json`. Source and reports remain on
Macintosh HD. The old `build`, `cache` and workspace `work` paths are preserved
as aliases to the dedicated `/Volumes/Macintosh HD2/ZunoOS` directory. The
active compiler disk and its verified base remain on the internal SSD in the
configured active-VM directory for build speed; the HD2 work entry links to
that disk. Saved QCOW backing paths continue to resolve. Private development signing keys remain
on the internal disk in the configured private root; the external build tree
contains only a link to them. Keys are outside the source repository and are
not included in public archives.

Before building, run `python3 scripts/start-storage-builder.py --check-storage`.
Start the retained compiler VM with `python3 scripts/start-storage-builder.py`.
It checks the expected APFS volume UUID, exports source, external project data
and the internal development-key directory, and boots the local storage init.
The guest mounts data at the matching host-absolute path, so build aliases also
resolve correctly inside Linux. It exposes the repository at `/mnt/zuno` as
before and initializes loop/binfmt support for both native targets.

For first installation of the guest init only, use `--bootstrap`; mount the
source share, install `scripts/storage-builder-init.sh` as
`/usr/local/sbin/zuno-storage-init`, then shut down cleanly. The migration report
records this setup and its verification. Generic `start-builder.sh` remains the
fresh-builder tool; a new VM must also receive the storage shares/bootstrap
before following the local alias layout.

Keep HD2 connected while any ZunoOS build or VM uses it. Shut down VMs cleanly
before ejecting it. A missing or differently identified volume must fail the
storage check, not redirect large outputs to the internal disk.

Migration copies use sparse files and SHA-256 readback. The mutable compiler
QCOW container is compacted separately, verified with a complete QEMU virtual
sector comparison, then retained on the fast internal SSD with a byte-identical internal base.
Its guest contents are unchanged by compaction; immutable release/evidence containers are not
recompressed. Internal duplicates are removed only after successful checks.

Concurrent cleanup in another chat removed 22 generated build directories,
including `desktop-diag7-*`, before this migration completed. Their historical
text/log evidence remains; exact original M8 raw generic baselines are no longer
present. The retained M2–M7 verified profiles, M9 A/B fixtures, M10.1 profiles,
compiler state and source/release archives remain available. Reproduction of
older M8-based scripts needs restoration/rebuild of those original baselines;
do not silently substitute different bytes under their old verified names.

HD2 transfer performance is substantially slower than the internal SSD. Keep
active compilation on the configured SSD VM; use HD2 for bulk build/archive
files. Record the storage location for OS performance measurements, and use a
verified SSD working copy when comparing against earlier SSD benchmarks.

## Verified replacement baselines — 14 November 2026

New source-built replacements are retained on HD2 at
`build/desktop-diag7-rebuilt-20261114-amd64` and
`build/desktop-diag7-rebuilt-20261114-arm64`. Both passed two-boot QEMU desktop
workflows, independent filesystem/state audits and automatic failure-diagnostic
capture with saved FAT evidence audits. The current C++/Rust project source was
compiled using the retained M4 SDKs; checksum-verified M6 Debian roots supply
kernel and system packages. Physical ARM64 remains pending.

These are new identities, including the current M10 desktop source and M8
recovery helpers. Historical `desktop-diag7-*` paths and old hashes remain
unrestored; do not relink historical overlays to these different images.
Use the new paths explicitly when preparing a new reproduction run.

Each folder contains `REBUILD-SHA256SUMS`, source/package provenance and
`REBUILD-VERIFIED.json`. Preserve the primary raw files and their backing chains.
The full results are in `evidence/rebuild-20261114/verified-results.json`.
A copy of the human-readable report is in HD2's `ZunoOS/rebuild-20261114`.

To rebuild again, first select fresh output names in the dated assembly/test
recipes; they intentionally reject existing outputs. Start the compiler with
the storage launcher, then run `bash scripts/rebuild-m8-20261114.sh` inside it.
The recipe configures/checks the retained compiler VM's NAT and temporary DNS
before assembly. It must only be used with this custom-init compiler VM.
QEMU runners are `test_rebuilt_desktop.py ARCH` and
`test_wifi_diagnostics.py ARCH --rebuild`; all test writes use separate overlays.
The saved-state audits use read-only Linux loop mounts. ARM64 diagnostic FAT
can be converted from its evidence overlay. The x86-64 diagnostic FAT can be
extracted through QEMU's raw block-driver view with byte offset 3222274048 and
size 536870912 over its qcow2 overlay; the extraction's size and FAT32 header
must be checked before auditing. Ordinary qemu-img dd skip was unsupported
and its empty output was discarded; it is not part of accepted evidence.

M12 compiler note: this custom-init compiler has no udev daemon. Mapper audits
use DM_DISABLE_UDEV=1 and explicit dmsetup mknodes for their own devices. An
initramfs socket left at /run/udev/control can otherwise falsely enable udev
synchronization and block private audit mappings. This is a compiler-only
condition; normal ZunoOS unlock must run before initramfs udev cleanup.
