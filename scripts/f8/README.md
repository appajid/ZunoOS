# F8 · ARM64 update and rollback

This qualification uses the existing ARM64 F7 preview, including the original 7-Zip account and archive. The F8 payload changes the version and development marker. It keeps the runtime out of the system image. Keep the parent disks and HD2 evidence in place. The project scripts depend on the existing local ZunoOS toolchain and public enrollment.

The build and verification commands below describe run 1. They create new files and will refuse occupied destinations. Do not rerun them on completed evidence. A new construction creates new verity parameters, so a different candidate requires a fresh review and new pins.

```sh
python3 -B scripts/start-storage-builder.py --check-storage
python3 -Bu scripts/f8-build.py 1
python3 -Bu scripts/f8-verify.py audit-1
python3 -Bu scripts/f8-trial.py preview 1
python3 -Bu scripts/f8-report.py preview 1
python3 -Bu scripts/f8-kit.py
```

The isolated builder writes a preview of the candidate to slot A on a new Seagate child. The original disk stays frozen. The preview uses RAUC to select A, then B. The signed test below starts again on an independent child of F7. This time slot A must be populated through the desktop picker. The rollback is an explicit RAUC selection after a healthy A boot. This workflow does not inject a boot failure.

## Offline handoff

Use the separately supplied SHA-256 of SHA256SUMS before running the offline kit. The custodian signs the one ARM64 manifest offline. Only arm64-update.cms goes in build/f8-r1/public-signatures. Preserve the original signed output in that directory.

## After the public signature returns

```sh
set -e
python3 -B scripts/start-storage-builder.py --check-storage
python3 -Bu scripts/f8-assemble.py
python3 -Bu scripts/f8-trial.py signed 1
python3 -Bu scripts/f8-report.py signed 1
```

The assembler checks the enrolled update certificate and revocation list, signature, exact manifest, frozen construction bundle and output. The guest must independently report trust verification, successful staging and a healthy A boot. App tests run without installer or runtime media. The last normal boot has no QA console. The report command checks the disk lineage, hashes and guest evidence. Use a fresh trial number if the QEMU run must be repeated. Do not repeat a successful assembly.

Each report has a checksum file relative to /Volumes/Macintosh HD2/ZunoOS/build/f8-r1. Keep VM overlays private. No publication or physical ARM64 result is included.
