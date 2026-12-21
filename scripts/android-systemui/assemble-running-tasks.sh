#!/bin/bash
set -euo pipefail
arch=$1
base=/srv/zuno-build/incr
out=$base/launcher/$arch
mkdir -p "$out"
cd "$out"
(cd "$base/$arch" && sha256sum -c system.sha256)
(cd "$base/launcher" && sha256sum -c launcher.sha256)
test ! -e system.img && test ! -e assembling.img
cp --sparse=always "$base/$arch/system.img" assembling.img
tmp=$(mktemp -d)
trap 'if mountpoint -q "$tmp"; then umount "$tmp"; fi; rmdir "$tmp"' EXIT
mount -o loop,rw,nosuid,nodev,noexec assembling.img "$tmp"
dir="$tmp/system/system_ext/priv-app/TrebuchetQuickStep"
apk="$dir/TrebuchetQuickStep.apk"
echo "1b1c916340d56b793b345cffba271a5e24869013ed31aa5c8818e7bc30136a38  $apk" | sha256sum -c -
metadata() {
    stat -c '%a %u %g %i' "$apk"
    python3 - "$apk" <<'PY'
import os,sys,json
print(json.dumps({k:os.getxattr(sys.argv[1],k).hex() for k in os.listxattr(sys.argv[1])},sort_keys=True))
PY
}
metadata > launcher-before.stat
mapfile -t artifacts < <(find "$dir/oat" -type f \( -name TrebuchetQuickStep.odex -o -name TrebuchetQuickStep.vdex \))
test "${#artifacts[@]}" = 2
rm -- "${artifacts[@]}"
cat "$base/launcher/TrebuchetQuickStep.apk" > "$apk"
metadata > launcher-after.stat
cmp launcher-before.stat launcher-after.stat
umount "$tmp"
e2fsck -fn assembling.img
mount -o loop,ro,noload assembling.img "$tmp"
(cd "$dir" && sha256sum -c "$base/launcher/launcher.sha256")
(cd "$tmp/system/system_ext/priv-app/SystemUI" && sha256sum -c "$base/systemui.sha256")
umount "$tmp"
mv assembling.img system.img
sha256sum system.img > system.sha256
chown builder:builder system.img system.sha256
