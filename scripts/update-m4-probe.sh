#!/bin/sh
set -eu
[ "$(uname -s)" = Linux ] && [ "$(id -u)" = 0 ] || exit 1
case "${1:-}" in /var/tmp/zuno-m4-pilot2-arm64|/var/tmp/zuno-m4-pilot-amd64) out=$1 ;; *) exit 2 ;; esac
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
(cd "$out" && sha256sum -c SHA256SUMS)
root=$(mktemp -d /var/tmp/zuno-root.m4probe.XXXXXX)
cleanup() { mountpoint -q "$root" && umount "$root" || true; rmdir "$root" 2>/dev/null || true; }
trap cleanup EXIT
mount -o loop "$out/rootfs.ext4" "$root"
install -m 755 "$repo/scripts/native-evidence.sh" "$root/usr/lib/zunoos/boot-evidence"
cleanup
trap - EXIT
e2fsck -fn "$out/rootfs.ext4"
(cd "$out" && sha256sum vmlinuz initrd.img rootfs.ext4 packages.tsv build.env > SHA256SUMS)
printf 'M4_PROBE_UPDATE_OK=%s\n' "$out"
