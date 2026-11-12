# M4 development evidence

These logs and pilots are diagnostic records, excluded from accepted statistics.

- `*-compile1.log`: initial native toolchain builds and Rust model tests.
- `arm64-pilot-build.log`: rejected image build because Debian had already created the seatd enablement link. The builder now uses an idempotent link operation.
- `arm64-pilot2-build.log` and `amd64-pilot-build.log`: subsequent pilot image builds.
- `arm64-pilot1.serial.log`: excluded pilot that completed protocol and interaction checks but stalled at the timeout collector matcher. The matcher omitted the event timestamp.
- `probe-update.log`: scoped pilot collector update after correcting the matcher.
- `arm64-pilot2.*` and `amd64-pilot1.*`: passing full pilots after the correction. The ARM64 trace also supplies a real positive fixture for evidence mutation tests.
- `*-final-build.log`: fresh final rootfs builds, Linux architecture model tests, and read-only image audits.

Only `evidence/m4` supplies final headline figures. Neither pilots nor excluded warm-ups contribute to them. Raw failure traces are preserved without whitespace normalization.
