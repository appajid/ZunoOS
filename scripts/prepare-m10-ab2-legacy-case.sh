#!/bin/sh
# Provision the old cache with the old runtime, without modifying its read-only OS slot.
set -eu
arch=$1;case=$2;label=$3
case "$arch:$case" in arm64:valid|amd64:valid|arm64:failed-boot|amd64:failed-boot);;*)exit 64;;esac
case "$label" in *[!a-z0-9-]*|'')exit 64;;esac
out=build/m10-ab2-$arch;image=$out/$label.img;[ -f "$image" ] && [ ! -L "$image" ]
exec 9>"/run/lock/zuno-ab2-$arch-$label.lock";flock -n 9
L=$(losetup --find --show --partscan "$image");r=$(mktemp -d);old=$(mktemp -d)
cleanup(){ for p in "$old/opt/zuno" "$old" "$r";do mountpoint -q "$p" && umount "$p" || :;done;losetup -d "$L";rmdir "$r" "$old";};trap cleanup EXIT
mount ${L}p6 "$r";mount -o ro ${L}p4 "$old";mount --bind "$r/apps" "$old/opt/zuno"
chroot "$old" /usr/bin/zuno-app-runtime install /usr/share/zuno/sample-bundle
chroot "$old" /usr/bin/zuno-app-runtime verify
printf '%s\n' "$case" > "$r/m9-test-case";rm -f "$r/m9-test-phase"
printf 'M10 signed migration document\n' > "$r/zuno-user/m10-upgrade-note.txt";chown 996:996 "$r/zuno-user/m10-upgrade-note.txt";chmod 600 "$r/zuno-user/m10-upgrade-note.txt"
python3 scripts/m103-user-tree.py "$r/zuno-user" "$out/$label-user-before.json"
python3 scripts/m103-user-tree.py "$r/apps" "$out/$label-legacy-apps-before.json"
python3 - "$out/$label-legacy-apps-before.json" <<'PY'
from pathlib import Path
import json,sys
assert any(x.endswith('/zuno-settings') for x in json.loads(Path(sys.argv[1]).read_text()))
PY
umount "$old/opt/zuno";umount "$old";sync -f "$r";umount "$r"
e2fsck -fn ${L}p6;echo M10_LEGACY_MIGRATION_CASE_READY "$arch" "$label"
