# M5 diagnostic attempts

All records in this directory are excluded from headline statistics.

- arm64-compile1.log records the rejected warning-as-error build. The indentation warning was fixed; arm64-compile2.log passes the early implementation.
- arm64-pilot-build.log is an initial build made before the full collector was staged. It was not used for acceptance.
- pilot2-build.log builds the first full ARM64 pilot and an initial x86-64 compile.
- arm64-arm64-pilot1.serial.log and its scanouts are the first full functional flow. It reaches clean logout but is rejected for Fontconfig cache errors. App and picker cache directories were added.
- pilot3-build.log builds the cache-corrected pilot and an older x86-64 image.
- arm64-pilot2.serial.log is rejected when the symlink-manifest check exposes the wrong ARM64 O_NOFOLLOW constant. Measurement never starts.
- pilot4-build.log includes the corrected ARM64 Linux no-follow regression test and image. Its outer wrapper later returns a shell error because the live wrapper file was edited during development; staged image creation had completed. The x86-64 build was restarted separately. Final builds use frozen, unchanged wrapper files.
- arm64-pilot3.* is the passing corrected ARM64 full pilot. Its raw trace is the positive control for 30 evidence mutation tests.
- amd64-pilot2-build.log and amd64-pilot1.* cover the corrected x86-64 pilot. The later final build also incorporates the reviewed picker Tab/Enter cancellation fix, which ordinary acceptance boots exercise.
- arm64-final-build.log and amd64-final-build.log contain fresh final builds, native model/runtime tests and read-only image audits.

Only evidence/m5 supplies final measured results. Passing pilots are not pooled with warm-ups or measured boots. Raw logs retain their original control characters and whitespace.

The initial ARM64 final read-only audit could not allocate a loop device because
the disposable maintenance builder had not loaded the loop module. Loading the
module fixed the builder prerequisite; arm64-final-audit.log records the passing
read-only audit of the unchanged image. ordinary-final-arm64/ is an additional
preflight ordinary boot of the final image, excluded from the final cohort.
