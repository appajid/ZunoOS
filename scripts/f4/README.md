# F4 | Extraction fault tests with two Windows applications

This test runs only in the disposable ARM64 QA guest used in F3. Keep the
F3 parent, signed package, payload, and the two original drives available.
The guest scripts require Bash and the test Wine prefix. Never invoke these
shell scripts directly on the host.

## Inspect the saved results

- In the HD2 directory ZunoOS/build/f4-r1, run
  `shasum -a 256 -c SHA256SUMS` to validate the archived evidence.
- In the checkout run `python3 -B scripts/f4/audit.py` to re-read the
  pinned ZIP on Seagate and check trial logs, output digests, timing,
  concurrent processes, memory pressure and screen captures.
- Only completed runs have result.json. Retain failed development trials
  separately. The report lists those failures. check-disks.py and the
  audit option --write update records. Use them only for new evidence.

## Repeat with new evidence roots

1. Check HD2 with `python3 -B scripts/start-storage-builder.py --check-storage`
   and verify Seagate before starting. Use the same Mac, dependencies and
   frozen F3 inputs described in scripts/f3/README.md.
2. In a copy of the test scripts, change every f4-r1 path in f4-7zip.py,
   stage.py, check-disks.py and audit.py to a fresh suffix. Retain the
   original F3 paths. Run `python3 -B scripts/f4/stage.py` from the
   project root. This stages the F3 ZIP, memory hook, output checker,
   Wine server and other runtime files plus the three F4 guest scripts.
3. Run `python3 -Bu scripts/f4-7zip.py recovery-1 recovery-2`.
   Each unique trial label uses a new child of the frozen disk. The
   32 MiB target is a temporary mount inside each guest. The intentional
   signal targets only the newly launched extractor PID in that VM after
   checking the executable name and partial allocation.
4. Once all guests have stopped, run `python3 -B scripts/f4/check-disks.py`
   then `python3 -B scripts/f4/audit.py --write`. Inspect any failed runs
   separately before reporting. The audit expects the English desktop
   and 1024 × 768 screen. A different layout can require new visual review.

The injector is for testing only. F4_INJECT_FULL enables a real failed
write to the tiny guest filesystem. The ordinary path checks space first.
Both paths use a fresh staging directory and the F3 known-member digest
guard. The surviving wrapper cleans up when the extractor dies. A whole
guest power loss requires a separate startup cleanup test.
