#!/bin/sh
# Development pilots only. Final images must be freshly rebuilt and audited read-only.
set -eu
[ "$(uname -s)" = Linux ] && [ "$(id -u)" = 0 ] || exit 1
arch=$1;out=/var/tmp/zuno-m6-pilot2-$arch
case "$arch" in arm64|amd64);;*)exit 2;;esac
[ -d "$out" ] && [ ! -L "$out" ] && [ -f "$out/SHA256SUMS" ] || exit 1
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
(cd "$out" && sha256sum -c SHA256SUMS)
e2fsck -fn "$out/rootfs.ext4"
root=$(mktemp -d /var/tmp/zuno-m6-probe.XXXXXX)
trap 'mountpoint -q "$root" && umount "$root" || true;rmdir "$root"' EXIT
mount -o loop,rw "$out/rootfs.ext4" "$root"
install -m 755 "$repo/scripts/desktop-evidence.sh" "$root/usr/lib/zunoos/boot-evidence"
sync
umount "$root"
e2fsck -fy "$out/rootfs.ext4"
sha=$(sha256sum "$repo/scripts/desktop-evidence.sh");sha=${sha%% *}
awk -v sha="$sha" '$2=="scripts/desktop-evidence.sh"{print sha "  " $2;next}{print}' "$out/source-inputs.sha256" > "$out/source-inputs.new"
mv "$out/source-inputs.new" "$out/source-inputs.sha256"
(cd "$out" && sha256sum vmlinuz initrd.img rootfs.ext4 packages.tsv build.env > SHA256SUMS)
printf 'M6_PILOT_PROBE_UPDATED arch=%s\n' "$arch"
