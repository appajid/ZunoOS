# F5 guided Windows installer on ARM64

This is a development integration for ZunoOS 1.3.16, using the real Files,
Apps, Rust controls and service path. The optional FEX + Wine runtime remains
a test overlay. Keep it separate from the signed release. The only supported
installer for this check is the pinned 7-Zip 26.06 x64 executable.

## Review existing results

With both project volumes mounted, use `python3 -B scripts/f5/audit.py`
from the project root. On HD2, run `shasum -a 256 -c SHA256SUMS` in
ZunoOS/build/f5-r1 to check the evidence manifest. Keep the original runs,
source disks and test overlays intact. Only completed trials produce
result.json. The report accounts for incomplete attempts separately.

## Reproduce on the original build Mac

Use a copy of these scripts with fresh F5 root names on both disks. Replace
the f5-r1 suffix in compile.sh, f5-7zip.py, check-disks.py and audit.py
together. Keep the previous fixture, FEX and F4 input references unchanged.

1. Verify the disks per docs/storage.md. In the compiler VM started by
   scripts/start-storage-builder.py, run `bash scripts/f5/compile.sh 2`.
   It uses the retained ARM64 SDK, builds the C++ shell and Rust broker
   offline, and writes their hashes and test log to HD2. Shut down that VM.
2. Run `python3 -Bu scripts/f5-7zip.py delete-2 keep-4` in the checkout.
   Each label uses a separate ARM64 VM and a fresh overlay. This requires
   HVF, QEMU, Pillow, Tesseract and the established local QA environment.
   The runner validates the base release, pins the runtime input disks
   read-only, and uses the pre-login QA console to mount the tested
   components and seed Files with a valid and an altered installer.
   The user actions are sent through the virtual keyboard and tablet.
3. With all guests powered down, run `python3 -B scripts/f5/check-disks.py`,
   then `python3 -B scripts/f5/audit.py --write`. These update the disk
   readback and CSV in the new evidence directory. Review any incomplete
   attempts and the captured screens before reporting results.

## Component boundaries

- The desktop exposes the guided Windows path when the ARM64 runtime
  marker exists at startup. The packaged installer must still match the
  size and hash in hardware-native/installer-file.hpp on open and confirm.
- The controls broker keeps the session check and fixed task list. ARM64
  rejects direct installation. The worker independently checks its copy
  before launching the installer and the installed file before registration.
- The service uses a dedicated non-login UID, private network and limited
  write access. The VM adapter temporarily provides that account and the
  unit, leaving the release disk unchanged. The service template is
  installed as zuno-windows@.service. The runtime uses the shared Wine
  system files and removes the temporary installer after successful setup.
- setup.sh is guest-only. Production packaging still needs a versioned
  runtime pack and permanent service/account setup before session startup.
  Requalify the resulting signed image and the missing-runtime path before
  exposing it to testers. Do not ship the QA console or the fixture loader.
