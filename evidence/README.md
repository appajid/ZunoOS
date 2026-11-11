# Evidence index

The M0–M1 report in `../docs/M0-M1-report.md` maps accepted runs to their logs.
All relative filenames in that report refer to this directory unless stated
otherwise. Raw boot artifacts remain in the local ignored `../build/` directory.

- `*-result.log`: verifier exit messages and checksum checks.
- `*-boot-*.log` and `arm64-clean-build2-boot.log`: serial-console output.
- `*-build-run*.log`: Linux rootfs build logs, including failed/cancelled attempts.
- `*-SHA256SUMS` and `*-packages.tsv`: manifests preserved independently of disks.
- `host-tests.log`, `clean-checkout-tests.log`, `format-check.log`, `clippy.log`:
  host-side verification. Intentional corruption tests may print `FAILED` for the
  checksum command; the authoritative test summary must still report zero failures.
- `builder-*`: builder image hash, firmware hash, provisioning and package records.
- `cleanup-guard-test.log`: real mounted-directory cleanup test; exit code zero
  means each assertion passed, including the expected cleanup refusal.
- `image-source-inputs.sha256`, `source-commit.txt`: provenance of image inputs.

Initial failed ARM64 verifier logs are retained and are not counted as accepted
boots. `amd64-build-run1.log` records the missing prerequisite and run 2 records
the cancelled terminal-dependent attempt. Runs 3 and 4 are the accepted x86 builds.


## ZunoOS M2

`m2/` contains the accepted separated-phase measurements, source provenance,
image checks, test results, environment description and raw/derived records.
`m2-attempt1/` preserves the rejected pilot and mixed-phase attempt, including
the final run that failed the preset RAM stability gate. Use only `m2/` for
headline results. Both architecture images are verified against their payload manifests.
`m2-before-fsck/` preserves the earlier pre-fix cohort and contributes no final
headline figures. `m2/audit.json` records the accepted final audit, including
positive boot-time filesystem checks and original SVG hashes.
