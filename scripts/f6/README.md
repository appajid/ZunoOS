# F6 ARM64 optional Windows runtime

Development profile for ZunoOS 1.3.16, 4 KiB ARM64 and Linux 7.3.4-zuno-m12.
The optional offline package is a read-only SquashFS volume. It combines
the pinned FEX and Wine builds, reduced x86-64 library tree, server,
worker, file sharing helper and matching ZRAM module. There is no Windows
image, 7-Zip installer, QA console, test data or signing material in the
runtime. The separate development OS image includes the shell and broker
from F5, UID 992, the system units, activation script and package pin.
Keep the QA disk chain private.

## Import and activation

Only on a disposable F6 guest, present the matching package as a read-only
virtual block device. The privileged provisioning step runs
`/usr/lib/zunoos/fex-runtime install DEVICE` with that specific virtual
device. The tool verifies the size, stages the package under the persistent
root-owned runtime directory, verifies SHA-256 and atomically renames it.
Power off and remove the package device. The shell detects the runtime at
next session startup. No package device is needed after import.

On startup zuno-fex.service checks the local copy against the built-in pin,
mounts it read-only, supplies the shared library view and only then makes
the Windows controls available. A missing or corrupt package leaves those
controls unavailable. On this profile ZRAM is enabled only when the runtime
is active and there is no existing swap. The Windows service still starts
on demand. The test uses Files and Apps for the guided 7-Zip workflow.

## Reproduction on the project Mac

Use a new numeric build ID and unused trial names. Preserve all parents.
Verify project storage and the Seagate UUID first. The build uses a private
compiler overlay on Seagate, the existing QEMU compiler kernel and the
checked F5 inputs. From the repository root the following is a sample
new run. This uses the existing HD2 and Seagate project directories.

```sh
set -e
python3 -B scripts/start-storage-builder.py --check-storage
python3 -B scripts/f6-build.py 2
python3 -B scripts/f6/verify-disks.py 2
python3 -B scripts/f6-7zip.py 2 trial-import import
python3 -B scripts/f6-7zip.py 2 trial-install install trial-import
python3 -B scripts/f6-7zip.py 2 trial-one cold trial-install
python3 -B scripts/f6-7zip.py 2 trial-two restore trial-one
python3 -B scripts/f6-7zip.py 2 trial-three normal trial-two
python3 -B scripts/f6/audit.py 2 trial-import trial-install trial-one trial-two trial-three
python3 -B scripts/f6-refusal.py 2 2
```

Use a separate evidence root for a new campaign to keep the original
SHA256SUMS inventory frozen. The restore stage restores the original
boot configuration so the final normal guest has no test console.
The archive helper is supplied only to the test console in instrumented
boots. The negative branch uses an independent guest and altered copy.
For the reviewed run use `python3 -B scripts/f6/audit.py 1 import-1 install-1 cold-1 cold-2 cold-3`.
