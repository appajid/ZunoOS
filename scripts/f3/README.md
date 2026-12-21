# F3 • Single-member ZIP on ARM64

Use the existing ZunoOS QA checkout and the original Mac with QEMU HVF,
Python 3.11 or later, Pillow and Tesseract. Run from the project root.
The scripts in this directory ending in .sh are **guest only**.
The reserve assumes one VM, one active QA job and one existing ZRAM device.
It changes guest swap and requires the test kernel module from F1.

## Review the original run

- On HD2, change into ZunoOS/build/f3-r1 and run
  `shasum -a 256 -c SHA256SUMS`. The manifest covers the HD2 files.
- From the project root with Seagate mounted, run
  `python3 -B scripts/f3/audit.py` to recheck the input ZIP, serial logs,
  saved text, timing and 7-Zip listing. The input is on Seagate.
  The reference pixels come from the visually inspected direct-1 capture.
  A changed window position, theme or font may need separate visual review.
- For full disk readback see check-disks.py. It **writes** parent-readback.json
  and needs all children shut down. Preserve the existing evidence.

## New experiment

1. Check storage with `python3 -B scripts/start-storage-builder.py --check-storage`.
   Verify the mounted Seagate drive. Keep the F1 and F2 source paths in place.
   Select fresh F3 roots in copies of the scripts by replacing ZunoOS-f3-r1
   and f3-r1 with new names. Create payload and arm64 directories on Seagate
   and arm64 in the new HD2 evidence root. Preserve earlier evidence.
2. Run `python3 -B scripts/f3/fixture.py` once. It reads the pinned F2
   mixed256.zip and creates the new ZIP exclusively. With no active guest,
   run `python3 -B scripts/f3/stage.py` to copy the F1 payload, F2 server and
   F3 guest scripts. The runner checks their hashes and signed release metadata.
3. Run `python3 -Bu scripts/f3-7zip.py direct-1 auto-1 auto-2 auto-3`.
   Each unique label creates one independent guest disk. The original
   direct-1 used the pre-reserve code saved in prototype/baseline. The
   current direct mode skips the reserve and output staging.
4. Once all guests stop, run `python3 -B scripts/f3/check-disks.py`, then
   `python3 -B scripts/f3/audit.py --write` to generate metrics.csv.
   Incomplete trials prevent issuing the full report. Keep all failures.

The publication check accepts only the known single.bin with its trusted
size and SHA-256. It uses two paths on the same guest filesystem. The
procedure depends on hard links. It does not implement a general extractor,
power-loss recovery or a new desktop action.
