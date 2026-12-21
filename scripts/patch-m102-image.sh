#!/bin/sh
# Only caller-created M10 regular-file clones, never physical devices.
set -eu
arch=$1;case "$arch" in arm64)disk=rootfs.ext4;;amd64)disk=zunoos-m8-thinkpad-bios.img;;*)exit 64;;esac
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd);out="$repo/build/m10.2-release-$arch"
[ -f "$out/$disk" ] && [ -f "$repo/build/m10.2-$arch/zuno-settings" ]
L=$(losetup --find --show --partscan "$out/$disk");part=$L;[ "$arch" != amd64 ] || part=${L}p1
root=$(mktemp -d);cleanup(){ mountpoint -q "$root" && umount "$root" || :;losetup -d "$L";rmdir "$root";};trap cleanup EXIT
mount "$part" "$root"
[ "$(cat "$root/etc/zunoos-m8-diagnostic")" = experimental-test-media-only ]
for f in usr/lib/zunoos/zuno-shell usr/lib/zunoos/zuno-picker usr/share/zuno/sample-bundle/zuno-settings;do install -m755 "$repo/build/m10.2-$arch/zuno-settings" "$root/$f";done
sha=$(sha256sum "$root/usr/share/zuno/sample-bundle/zuno-settings");sha=${sha%% *};sed -i "s/^sha256=.*/sha256=$sha/" "$root/usr/share/zuno/sample-bundle/manifest"
# This new disposable clone uses a fixed test-only personal directory.
python3 - "$root" <<'PY'
import sys,shutil,os
from pathlib import Path
p=Path(sys.argv[1])/'var/lib/zuno-user'
shutil.rmtree(p);p.mkdir(mode=0o700);os.chown(p,996,996)
for n in range(90):
 f=p/f'entry-{n:03}.txt';f.write_text('Original seeded note\n');f.chmod(0o600);os.chown(f,996,996)
PY
sync;umount "$root";e2fsck -fn "$part"
cleanup;trap - EXIT
sha256sum "$out/$disk" > "$out/image.sha256"
printf 'M102_IMAGE_PATCHED %s\n' "$arch"
