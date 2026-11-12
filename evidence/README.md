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

## ZunoOS M3

`m3/` is the accepted graphics cohort: six measured boots with 36 RAM snapshots,
126 real input actions, 12 scanouts and all three logout methods on each target.
Two additional fault boots verify compositor/client/socket cleanup after SIGKILL;
their six RAM snapshots do not contribute to headline normal-boot statistics.
`m3/warmup/` contains two excluded warm-ups. `m3-development/README.md` classifies
the rejected pilots and intermediate build failures.

`runs.csv` and `summary.json` are derived from closed serial streams, not authored
measurements. `audit_graphics.py` re-parses each record, checks final log and pixel
hashes, and verifies a control-background change clear of cursor positions.
The self-test rejects a modified RAM record and a corrupt PNG. `audit.json`
records the final acceptance counts. Expected failure boots have a failed service
result; normal boots must return successful, inactive sessions after logout.

Image audit JSON/logs establish native ELF targets, locked accounts, original
branding, source/configuration byte matches, dependency resolution, package
absence and filesystem occupancy. The post-suite checks verify unchanged base
images. Staged image source manifests can contain older analysis tooling; the
executed runner is independently snapshotted and its hash is checked per run.
`source-verify.log` compares current production inputs and compilation sources.

`docs/M3-report.md` provides the verified interpretation and scope. The source
archive excludes raw disk images and compiler roots, which remain local under
the ignored build directory. No physical-hardware or complete-desktop claim is
established by the virtual graphics cohort.

## ZunoOS M4

`m4/` contains six measured native app/service boots, three per architecture,
with 54 RAM snapshots, 6000 timed IPC calls, 132 GUI writes and 18 scanouts.
Each boot includes a service pause, timeout reconciliation and crash recovery.
`ordinary/` contains two boots without fault injection; `warmup/` contains two
excluded warm-ups. `m4-development/README.md` classifies diagnostic attempts.

`audit_native.py` re-parses closed serial logs, verifies record and pixel hashes,
checks visible preference changes, and rejects altered RAM data and corrupt PNGs.
`runs.csv` and `summary.json` are derived measurements. Image audits and source
fingerprints verify production bytes, native ELF targets, locked accounts,
package inventories and filesystem occupancy. Post-suite checks verify that
snapshot boots left the golden images unchanged. The source archive excludes
raw disks and compiler roots. See `docs/M4-report.md` for scope and limitations.

## ZunoOS M5

`m5/` contains the application contract acceptance cohort: six measured boots,
54 RAM snapshots, 30 scanouts, 12 approved reads, 36 outside-path denials,
48 authorization probes, six cancellations and six pending-request revocations.
Each boot includes three extra stop/restore cleanup cycles. `ordinary/` checks
Tab/Enter picker cancellation and pointer approval without test injection;
`warmup/` is excluded from statistics. `m5-development/README.md` classifies
rejected builds/pilots and the passing analysis control fixture.

`audit_application.py` re-derives records from closed raw logs, checks provenance
and pixel hashes, and confirms visible document and restored-state changes.
Negative controls reject altered RAM data and a corrupt picker image. Package
comparisons, native ELF/dependency audits, immutable input fingerprints and
post-suite golden-image checks accompany the cohort. The source archive excludes
raw disks and compiler roots. Results are limited to the documented QEMU profile.

## ZunoOS M6

m6/ contains six measured desktop workflows, three per architecture: 54 RAM
snapshots and 54 scanouts, twelve acknowledged preference writes, six approved
file reads, eighteen path denials, 36 launcher API denials and twelve privileged
shell-role denials. Each boot verifies same-process minimize/restore, real move
and resize, app close and a new process on relaunch. ordinary/ contains full
workflows without test injection; warmup/ is excluded from measured statistics.
m6-development/README.md classifies pilots and harness corrections.

audit_desktop.py re-parses closed logs, checks source/image/log/pixel hashes,
re-derives window geometry, compares compositor configure dimensions and verifies
visible preference changes. Negative controls reject an altered RAM record and
a corrupt scanout. Source/binary/package audits and post-suite golden-image
checks accompany the cohort. Raw images and compiler roots are excluded from the
source archive. The M3 comparison is historical across differing workloads.

M6 window-buttons/ contains two additional ordinary boots testing the pointer
maximize, restore, minimize and close hit regions on each architecture. Their ten
scanouts, same-PID evidence and geometry are independently audited, outside the
RAM cohort. m6-attempt1/ preserves the rejected helper-startup attempt; no measured
boot began there. The accepted cohort explicitly forbids the unused input-method
helper and retains the original resource gates.

The pre-layout functional cohort is retained under m6-before-layout-fix. Visual
QA rejected its footer/card overlap. The corrected final cohort exercises
640 by 600 Settings geometry and client-side minimum enforcement; the earlier
cohort and layout-smoke failure contribute no accepted measurements.

## ZunoOS M7

m7/ contains three x86-64 fresh-prefix Windows app workflows and one ordinary
native desktop regression boot. The optional Wine64 profile verifies the pinned
7-Zip 26.06 x64 vendor installer, actual Windows File Manager save/reopen,
independent ZIP contents/CRC, vendor uninstall, registration/file removal and
failed launch after uninstall. Four RAM phases distinguish idle, app open,
retained-prefix uninstall and explicit profile reset: 36 samples, 21 measured
scanouts and zero Wine processes in both cleanup phases. User files survive
uninstall and are preserved outside the prefix before explicit reset.

The original 128 MiB aggregate Wine PSS target is unmet (median 139.50 MiB).
M7 is a verified functional proof with an open footprint limitation, not a claim
that all original resource targets passed. The earlier after-uninstall growth
target also was not consistently met; the revised protocol retains that data
and measures full reset separately. Raw rejected pilots and protocol amendments
remain under m7-development/ and docs/M7-design.md. Wine startup diagnostics are
retained, and compatibility is limited to the tested app/version/workflow.

audit_windows.py re-derives records, hashes and GUI scanouts, independently reads
the exported ZIPs, and rejects altered RAM and a corrupt image. Package/input
inventories, read-only audits, post-suite golden-image checks, 22 M7 evidence
cases and existing host/desktop tests accompany the cohort. The source archive
excludes runtime/compiler disk images and downloaded vendor installers.
