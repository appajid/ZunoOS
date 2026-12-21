#!/bin/bash
set -euo pipefail
umask 077
out=/alpha/arm64-qemu-probe
mkdir "$out"
scratch=$(mktemp -d)
cleanup() {
    mountpoint -q "$scratch" && umount "$scratch"
    rmdir "$scratch"
}
trap cleanup EXIT
mount -t tmpfs -o size=2600M tmpfs "$scratch"
input=/alpha/arm64/root.squashfs
root="$scratch/root"
unsquashfs -no-progress -processors 2 -d "$root" "$input" >/dev/null
dropin="$root/etc/systemd/system/systemd-suspend.service.d"
mkdir -p "$dropin"
install -m644 /mnt/zuno/tests/alpha-session/arm64-sleep-probe.conf "$dropin/90-zuno-qemu-probe.conf"
mksquashfs "$root" "$out/root.squashfs" -comp gzip -Xcompression-level 1 -b 131072 \
    -processors 2 -noappend -no-progress >/dev/null
sha256sum "$input" "$out/root.squashfs" > "$out/roots.sha256"
stat -c '%s %n' "$input" "$out/root.squashfs" > "$out/root-size.txt"
echo ALPHA_ARM_QEMU_PROBE_BUILT
