#!/bin/sh
set -eu
arch=$1;case=$2;label=$3
case "$case" in valid|failed-boot|bad-signature|wrong-arch|baseline|interrupted);;*)exit 64;;esac
case "$label" in *[!a-z0-9-]*|'')exit 64;;esac
image="build/m10-ab2-$arch/$label.img";[ -f "$image" ] && [ ! -L "$image" ]
exec 9>"/run/lock/zuno-ab-$arch-$label.lock";flock -n 9
L=$(losetup --find --show --partscan "$image");r=$(mktemp -d)
trap 'mountpoint -q "$r" && umount "$r" || :;losetup -d "$L";rmdir "$r"' EXIT
mount ${L}p6 "$r";printf '%s\n' "$case" > "$r/m9-test-case";rm -f "$r/m9-test-phase"
printf 'M10 signed migration document\n' > "$r/zuno-user/m10-upgrade-note.txt";chown 996:996 "$r/zuno-user/m10-upgrade-note.txt";chmod 600 "$r/zuno-user/m10-upgrade-note.txt"
python3 scripts/m103-user-tree.py "$r/zuno-user" "build/m10-ab2-$arch/$label-user-before.json"
python3 scripts/m103-user-tree.py "$r/apps" "build/m10-ab2-$arch/$label-legacy-apps-before.json"
sync;umount "$r";e2fsck -fn ${L}p6;echo M10_AB_CASE_READY "$arch" "$label"
