#!/bin/sh
set -eu
[ "$(uname -s)" = Linux ] && [ "$(id -u)" = 0 ] && [ "$#" = 3 ] || exit 64
result=$(realpath "$1");evidence=$(realpath "$2");arch=$3
out=${ZUNO_RESULT_LOGS:-/mnt/zuno/evidence/desktop-next/final-$arch-logs}
mkdir -p "$out";root=$(mktemp -d);fat=$(mktemp -d);L=;E=
cleanup(){ mountpoint -q "$root" && umount "$root" || :;mountpoint -q "$fat" && umount "$fat" || :;[ -z "$L" ] || losetup -d "$L";[ -z "$E" ] || losetup -d "$E";rmdir "$root" "$fat";};trap cleanup EXIT
L=$(losetup --find --show --partscan --read-only "$result");part=$L
if [ "$arch" = amd64 ];then part=${L}p1;ep=${L}p2;else E=$(losetup --find --show --read-only "$evidence");ep=$E;fi
mount -o ro,noload "$part" "$root";mount -o ro "$ep" "$fat"
cmp "$root/var/lib/zuno-user/note.txt" - <<'NOTE'
Welcome to ZunoOS.
NOTE
[ "$(stat -c '%a:%u' "$root/var/lib/zuno-user/note.txt")" = 600:996 ]
[ "$(cat "$root/var/lib/zuno-user/.appearance")" = 1 ]
find "$root/var/lib/zuno-user/.Trash" -mindepth 1 -maxdepth 1 -name '*-renamed' | grep -q .
find "$root/var/lib/zuno-user" -maxdepth 2 -printf '%m %U %P\n'
if [ "$arch" = amd64 ];then
 [ ! -e "$root/var/lib/zuno-windows/prefix/drive_c/7-Zip/7zFM.exe" ]
 [ -s "$root/var/lib/zuno-windows/prefix/drive_c/work/welcome.txt" ]
 [ ! -L "$root/var/lib/zuno-windows/prefix/dosdevices/z:" ]
 echo WINDOWS_REMOVED_WORK_PRESERVED_Z_DRIVE_ABSENT
fi
cp "$fat/zunoos-m8/"*.log "$out/"
grep -h 'KEYTRACE.*code=68' "$out/"keytrace*.log
printf 'DESKTOP_RESULT_AUDIT_PASSED arch=%s\n' "$arch"
cleanup;trap - EXIT
