#!/bin/sh
# Offline development-image probe update; no mounted or host disks.
set -eu
[ "$(uname -s)" = Linux ] || exit 1
[ "$#" = 1 ] || exit 2
out=$1
case "$out" in /var/tmp/zuno-m2-arm64|/var/tmp/zuno-m2-amd64) ;; *) exit 2 ;; esac
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
(cd "$out" && sha256sum -c SHA256SUMS)
cp "$out/SHA256SUMS" "$repo/evidence/m2/$(basename "$out")-pre-probe-SHA256SUMS"
commands=$(mktemp)
extracted=$(mktemp)
trap 'rm -f "$commands" "$extracted"' EXIT
printf 'rm /usr/lib/zunoos/boot-evidence\nwrite %s/scripts/boot-evidence.sh /usr/lib/zunoos/boot-evidence\nset_inode_field /usr/lib/zunoos/boot-evidence mode 0100755\n' "$repo" > "$commands"
debugfs -w -f "$commands" "$out/rootfs.ext4"
debugfs -R 'cat /usr/lib/zunoos/boot-evidence' "$out/rootfs.ext4" > "$extracted"
cmp "$repo/scripts/boot-evidence.sh" "$extracted"
e2fsck -fn "$out/rootfs.ext4"
(cd "$out" && sha256sum vmlinuz initrd.img rootfs.ext4 packages.tsv build.env > SHA256SUMS)
printf 'PROBE_UPDATE_VERIFIED=%s\n' "$out"
