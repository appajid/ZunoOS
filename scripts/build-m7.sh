#!/bin/sh
# Optional x86-64 compatibility fixture, built only in a disposable Linux VM.
set -eu
[ "$(uname -s)" = Linux ] && [ "$(id -u)" = 0 ] || exit 1
[ "$#" = 2 ] || { echo 'usage: build-m7.sh <verified-M6-amd64-dir> <fresh-output>' >&2; exit 2; }
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
base=$(realpath "$1");out=$2
[ ! -e "$out" ] || exit 1
(cd "$base" && sha256sum -c SHA256SUMS)
[ "$(sed -n 's/^ZUNO_PROFILE=//p' "$base/build.env")" = desktop ] || exit 1
mkdir -p "$out";out=$(realpath "$out")
cp "$base/vmlinuz" "$base/initrd.img" "$base/packages.tsv" "$out/"
mv "$out/packages.tsv" "$out/base-packages.tsv"
cp --reflink=auto "$base/rootfs.ext4" "$out/rootfs.ext4"
truncate -s 3072M "$out/rootfs.ext4"
e2fsck -fp "$out/rootfs.ext4" || [ "$?" = 1 ]
resize2fs "$out/rootfs.ext4"
root=$(mktemp -d /var/tmp/zuno-m7-root.XXXXXX)
cleanup(){ mountpoint -q "$root/dev" && umount "$root/dev" || :; mountpoint -q "$root/proc" && umount "$root/proc" || :; mountpoint -q "$root" && umount "$root" || :; rmdir "$root"; }
trap cleanup EXIT
mount -o loop "$out/rootfs.ext4" "$root"
mount -t proc proc "$root/proc";mount --bind /dev "$root/dev"
cp /etc/resolv.conf "$root/etc/resolv.conf"
chroot "$root" apt-get update
chroot "$root" apt-get install -y --no-install-recommends wine64 fonts-wine
chroot "$root" apt-get clean
# Package indexes are build-time metadata; dpkg inventory remains installed.
find "$root/var/lib/apt/lists" -mindepth 1 -maxdepth 1 -exec rm -rf -- {} +
chroot "$root" useradd --system --uid 992 --user-group --no-create-home --shell /usr/sbin/nologin zuno-windows
mkdir -p "$root/usr/share/zunoos/windows"
(cd "$repo/cache/m7" && printf '%s\n' '9b697f65ecc2d9b0152f5ee96d72dde522a7827690349d9307935dacf40f42ec  7z2606-x64.exe' | sha256sum -c -)
cp "$repo/cache/m7/7z2606-x64.exe" "$root/usr/share/zunoos/windows/"
cp "$repo/config/windows/app.lock.json" "$root/usr/share/zunoos/windows/"
install -m755 "$repo/scripts/windows-workflow.sh" "$root/usr/lib/zunoos/windows-workflow"
install -m755 "$repo/scripts/windows-evidence.sh" "$root/usr/lib/zunoos/boot-evidence"
cp "$repo/config/windows/zuno-windows-test.service" "$root/etc/systemd/system/"
chroot "$root" dpkg-query -W '-f=${binary:Package}\t${Version}\t${Architecture}\n' > "$out/packages.tsv"
cp "$base/build.env" "$out/build.env"
printf 'ZUNO_OPTIONAL_COMPAT=wine64-7zip2606-x64\n' >> "$out/build.env"
cp "$base/SHA256SUMS" "$out/base-SHA256SUMS"
(cd "$repo" && find config/windows -type f -print; printf '%s\n' scripts/build-m7.sh scripts/audit-m7-image.sh scripts/windows-workflow.sh scripts/windows-evidence.sh docs/M7-design.md) | while read -r f; do (cd "$repo" && sha256sum "$f"); done > "$out/source-inputs.sha256"
cleanup;trap - EXIT
(cd "$out" && sha256sum vmlinuz initrd.img rootfs.ext4 packages.tsv build.env > SHA256SUMS)
printf 'M7_BUILD_OK\n'
