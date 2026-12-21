# M10.1 reproduction

The test profiles are fresh regular-file clones of the retained generic
`build/desktop-diag7-*` images. They are separate from the ThinkPad USB and the
signed M9 A/B fixtures. Never use a physical block device with these scripts.

On the Mac, create `build/m10-preview-arm64` and `build/m10-preview-amd64`.
APFS-clone the ARM64 `rootfs.ext4`, `vmlinuz`, `initrd.img`, `evidence.vfat` and
x86-64 `zunoos-m8-thinkpad-bios.img` from the respective generic source profile.
Require fresh directories. Retain the source goldens unchanged.

In the existing pinned Linux builder, mount the repository at `/mnt/zuno`, load
the loop module and enable amd64 binfmt execution. For each architecture run:

```sh
sh scripts/build-m10-native.sh ARCH
sh scripts/patch-m10-image.sh ARCH
```

The build uses the existing pinned M4 compiler root, strict C++ warnings, size
optimization and LTO. It builds the complete native binary and runs 28 filesystem
and rendering assertions. `patch-m10-image.sh` replaces only the three native
payload copies and the sample-bundle digest, and seeds 90 private test notes
inside this new disposable clone. Its test-only user-directory reset must
never be applied to personal or physical installation data. Other first-party
services and compatibility packages remain from the source fixture.

On the Mac run each complete GUI sequence:

```sh
python3 scripts/test_m10.py arm64
python3 scripts/test_m10.py amd64
```

The runner creates a separate qcow2 overlay and performs real QMP keyboard and
pointer actions through two full boots, waiting for the settled resource
collector before interaction. It creates a note, moves it to Trash, restores
it, renames it, rejects an overwrite, verifies selection preservation, changes
wallpaper, overflows the bounded activity history and exercises native Settings
IPC and maximize. It powers off through the desktop controls. The second boot
reopens the saved note. ARM64 uses HVF on the development Mac; x86-64 uses TCG.
Both have 1024 MiB RAM, two vCPUs, a 1024x768 virtual output and no NIC.

After each sequence has stopped, merge its overlay for independent read-only
inspection:

```sh
qemu-img convert -f qcow2 -O raw evidence/m10/ARCH-workflow.qcow2 build/m10-preview-ARCH/audit.img
```

In Linux run `sh scripts/audit-m10-state.sh ARCH`. It uses a read-only loop,
`e2fsck -fn`, and a `ro,noload` mount. It verifies exact saved bytes, file/owner
permissions, empty Trash after undo, persisted appearance, expected visible-file
count and all three native payload copies. It exports the two guest boot logs
with three settled samples each. Back on the Mac,
`python3 scripts/summarize_m10.py` requires both GUI results, both independent
storage audits, the 28-assertion logs, serial fingerprints and the post-error
selection regression before producing `evidence/m10/verified-results.json`.

The GUI suite and resource collection have fixed scopes. They do not certify
physical hardware, authenticated lock, a notification protocol, general file
editing, IME, accessibility interfaces, every output size or signed M9 desktop
integration. Rejected pilot logs are retained under `pilot-selection` and are
not included in accepted results. No private credentials are recorded.
