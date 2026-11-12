# M3 development evidence

These pilots and intermediate builds are excluded from the accepted M3 cohort.
Use `../m3` for the measured runs, fault checks and final statistics.

| Attempt | Finding and disposition |
|---|---|
| ARM64 pilot | Weston found no DRM device; rejected |
| ARM64 pilot v2 | Waiting on an unexposed DRM device unit timed out; rejected |
| ARM64 pilot v3 | Explicit GPU loading still needed a udev systemd tag for device-unit ordering; rejected |
| ARM64 pilot v4 | DRM opened, but evdev input nodes were unavailable; rejected |
| ARM64 pilot v5 | Real surface/input/logout worked, but activation caused a second idle draw and Fontconfig had no writable cache; rejected |
| Final ARM64 smoke check | Fresh corrected image passed functional checks; builder remained active and an earlier runner hashed before QEMU termination, so excluded |

The first native compiler build completed but its cleanup guard rejected the new
compiler scratch-directory prefix. The guard was corrected and later compiler
roots cleaned successfully. `arm64-compile-final.log` was followed by another
native compilation in `arm64-frozen-final.log`; the latter supplies the accepted
client. The final AMD64 compilation/build is in `amd64-frozen-final.log`.

The first AMD64 rootfs attempt printed BUILD_OK and then a shell syntax error
because its shared script changed during execution. It is not an accepted build.
Both final images were freshly created using staged, frozen inputs. Final image
audits are copied into the accepted evidence directory as well as retained here.

`arm64-update2.log` correctly rejected a stale image manifest after a diagnostic
read/write mount changed filesystem metadata. The image was checked and the
intermediate manifest regenerated before continuing. Final audits use
`ro,noload` mounts and confirm unchanged image hashes afterward. None of these
intermediate modified images supplies accepted headline results.

Build-tool warnings are retained. Runtime acceptance uses the final serial logs,
image audits, current source/binary fingerprints and closed-stream checksums.
Some failed pilots have serial logs without JSON results because the runner
aborted at their gate. Their source/binary variants are not claimed reproducible.
