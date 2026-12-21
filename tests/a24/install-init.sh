#!/bin/sh
set -eu
trap 'r=$?;echo A24_INSTALL_EXIT=$r;sync;mount -o remount,ro /||:;poweroff -f' EXIT
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mount -t devtmpfs devtmpfs /dev
mkdir -p /run;mount -t tmpfs -o mode=0755,size=96M tmpfs /run
mkdir -p '/Volumes/Macintosh HD2/ZunoOS'
mount -t 9p -o trans=virtio,version=9p2000.L m12storage '/Volumes/Macintosh HD2/ZunoOS'
a=$(cat /etc/a24-arch);d="/Volumes/Macintosh HD2/ZunoOS/build/a24-r2-$a"
source=$d/install-template.img;hash=$(cut -d' ' -f1 "$d/base-image.sha256")
modprobe -a loop dm_crypt xts vfat nls_cp437 nls_ascii nls_utf8
bin=/usr/bin/zuno-provision
for kind in mismatch short reuse eof;do
 echo "A24_CASE=$kind"
 set +e
 "$bin" "$source" "$d/refused-$kind.img" "$a" "$hash" --create-new-image
 r=$?
 set -e
 test "$r" = 3;test ! -e "$d/refused-$kind.img";echo "A24_GUARD_PASS=$kind"
done
if "$bin" "$source" "$d/refused-nontty.img" "$a" "$hash" --create-new-image </dev/null;then exit 1;fi
test ! -e "$d/refused-nontty.img";echo A24_GUARD_PASS=nontty
printf 'preserve\n' > "$d/existing.img"
if "$bin" "$source" "$d/existing.img" "$a" "$hash" --create-new-image;then exit 1;fi
test "$(cat "$d/existing.img")" = preserve;echo A24_GUARD_PASS=existing
# After a cancelled read the tool must have restored ECHO on the terminal.
stty -a | grep -q ' echo ';echo A24_TERMINAL_RESTORED
printf '%s %s\n' "$a" "$hash" > /etc/zunoos/install-source.pin
chmod 644 /etc/zunoos/install-source.pin
echo A24_CASE=install
"$bin" "$source" "$d/installed.img" "$a" "$hash" --create-new-image
test -s "$d/installed.luks-header"
echo A24_FRESH_INSTALL_PASS
