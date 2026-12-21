# M9 reproduction and evidence

This is a single-disk, disposable QEMU profile. Never pass a physical device to
these scripts. The ThinkPad media is a different retained M8 artifact.

Prerequisites: the retained M8 `desktop-diag7-*` goldens, pinned M4 compiler
roots, the documented ARM64 Linux builder with amd64 binfmt support, RAUC 1.13,
cryptsetup-bin, squashfs-tools, parted and architecture-specific GRUB tools.
Package resolution uses `config/builder.sources.list`; package inventories are
retained in `build/m9-stage-*/packages.tsv`. Allow at least 15 GiB of free build
workspace for a fresh generation. This is build scratch, not installed OS RAM.

Create fresh regular-file stage clones on the Mac (APFS `cp -c`):

```sh
mkdir -p build/m9-stage-arm64 build/m9-stage-amd64
cp -c build/desktop-diag7-arm64/rootfs.ext4 build/m9-stage-arm64/stage.img
cp -c build/desktop-diag7-amd64/zunoos-m8-thinkpad-bios.img build/m9-stage-amd64/stage.img
```

In the root Linux builder, with the repository mounted at `/mnt/zuno`, run one
architecture at a time:

```sh
sh scripts/build-m9-controller.sh arm64
sh scripts/prepare-m9-root.sh arm64
sh scripts/build-m9-payloads.sh arm64
```

Repeat for amd64. Finalize each bundle set on the Mac with
`python3 scripts/finalize_m9_payloads.py ARCH`; it uses APFS cloning to create a
signature-tampered copy. Back in Linux run `sh scripts/build-m9-disk.sh ARCH`.
Only the development public certificate is embedded; private development keys
remain under private `build/m9-keys` and must not be distributed.

The payload builder records each raw filesystem's SHA-256, verifies its signed
bundle and removes redundant candidate raw copies. After independently checking
the factory disk's slot-A prefix against `system-image-hashes.json`, its retained
`root-v1.squashfs` can also be removed. Preserve the factory image and signed
bundles. The build is pinned to package snapshots but does not claim bit-for-bit
reproducibility: keys, certificates, UUIDs and timestamps vary.

For each fresh test case, APFS-clone the factory disk to
`build/m9-ARCH/CASE.img`. In Linux, run
`python3 scripts/m9-case-storage.py prepare ARCH CASE ARCH-CASE`. On the Mac run
`python3 scripts/test_m9.py ARCH CASE ARCH-CASE`. A fresh label and log path are
required. For `wrong-arch`, clone the opposite architecture's trusted `v2.raucb`
into the tested architecture's bundle directory as `wrong-arch.raucb` first.
Both architectures use the same development certificate so this tests actual
compatibility rejection after signature validation.

Cases: baseline, bad-signature, wrong-arch, valid, failed-boot, interrupted.
The interrupted case stops QEMU during reported 60% image-copy progress and
restarts the same disk. This is a controlled hypervisor power cut, not a model
of every physical controller's write-cache behavior. `failed-boot` installs a
correctly signed image with a deliberately failing native shell, and exercises
real boot-health rejection and GRUB fallback.

After the VM powers off, independently audit in Linux with
`python3 scripts/m9-case-storage.py audit ARCH CASE ARCH-CASE`. A guest pass
marker alone is insufficient. The audit validates the unchanged factory-root
prefix, exact candidate hashes (or a nonzero partial candidate), GRUB state,
native-user file, token and schema. Rejections also require a completely
unchanged zero-filled inactive slot and the actual signature/compatibility
error. Only after an audit passes may its disposable case disk be removed.
Keep raw logs, result JSON and audit JSON. `m9-audit-queue.sh` and
`m9-run-remaining.py` record the fixed sequence used after the initial baseline
and ARM64 tests; use the individual commands for a fresh complete run.

Run write-heavy cases serially. The runner requires at least 1 GiB free host
space and rejects QEMU I/O-error states. Audit and remove each case clone before
the next run; disk blocks used by a deleted guest staging file remain allocated
inside a raw host image. Earlier host-space failures and the corrected fixture
cleanup error are retained as rejected runs, not counted as passing evidence.

`evidence/m9` contains the accepted serial logs, twelve individual audit records,
idle RAM samples, controller unit/rebuild logs, payload fingerprints, footprint
measurements and final evidence index. The source goldens and final signed
artifacts remain local under ignored `build/`; multi-gigabyte images and private
keys are excluded from downloadable reports.
