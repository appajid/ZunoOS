#!/bin/bash
# Only the copy-on-write assembly device can be written. No signing or key inputs.
set -euo pipefail
export LC_ALL=C
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mountpoint -q /dev || mount -t devtmpfs dev /dev
mkdir /run/zbuild
mount -t tmpfs -o size=768m tmpfs /run/zbuild
cd /run/zbuild
mkdir root
dev=/dev/vdb3
test "$(cat /sys/block/vdb/serial)" = "zuno-r2-@ARCH@"
test "$(blkid -s LABEL -o value "$dev")" = C2ROOT
test "$(blockdev --getro "$dev")" = 0
if findmnt -rn -S "$dev"; then exit 20; fi
mount -t ext4 "$dev" root
test "$(cut -d ' ' -f1 root/etc/zunoos/install-source.pin)" = @ARCH@
inventory(){
 (cd "$1"
  find . -printf '%p %y %m %U %G %l\n' | sort
  find . -type f ! -path "$2" ! -path "$3" -print0 | sort -z | xargs -0 sha256sum)
}
inventory root ./boot/initrd.img ./boot/initrd.img > root.before
file=root/boot/initrd.img
sha256sum "$file" root/boot/vmlinuz root/boot/grub/grub.cfg
echo "@INIT@  $file" | sha256sum -c
unmkinitramfs "$file" ir
test -s ir/init
test ! -d ir/main
test ! -e ir/scripts/zuno-rescue-root-check
test ! -e ir/scripts/zuno-fault
echo "e4af112fd0d528fcb9b6094a9a2dd529b8936310d6939f7272299951b9a27448  ir/scripts/local" | sha256sum -c
test "$(grep -Fc 'checkfs "${ROOT}" root "${FSTYPE}"' ir/scripts/local)" = 1
sed '/checkfs "${ROOT}" root "${FSTYPE}"/c\	. /scripts/zuno-rescue-root-check || { echo "Rescue check unavailable"; while :; do sleep 30; done; }' ir/scripts/local >local.new
grep -F '. /scripts/zuno-rescue-root-check' local.new
sh -n local.new
cat local.new >ir/scripts/local
base64 -d >ir/scripts/zuno-rescue-root-check <<'ZEND'
@BASE64@
ZEND
chmod 755 ir/scripts/zuno-rescue-root-check
sh -n ir/scripts/zuno-rescue-root-check
echo '@GUARD@  ir/scripts/zuno-rescue-root-check' | sha256sum -c
touch -r ir/scripts/functions ir/scripts/local ir/scripts/zuno-rescue-root-check
inventory ir /none /none > init.expected
pack(){
 (cd ir; find . -print0 | sort -z | cpio --quiet --reproducible -o -0 -H newc)
}
if command -v zstd >/dev/null; then pack | zstd -q -5 -T1 > init.new; else pack | gzip -n -6 > init.new; fi
unmkinitramfs init.new check
inventory check /none /none >init.actual
diff -u init.expected init.actual
cmp check/scripts/local local.new
cmp check/scripts/zuno-rescue-root-check ir/scripts/zuno-rescue-root-check
test ! -e check/scripts/zuno-fault
echo ZUNO_R2_INITRAMFS_CONTENT_OK
stat -c 'INITRD %n %s' "$file" init.new
cat init.new > "$file"
cmp "$file" init.new
sha256sum "$file" root/boot/vmlinuz root/boot/grub/grub.cfg
inventory root ./boot/initrd.img ./boot/initrd.img > root.after
diff -u root.before root.after
sha256sum root.before root.after
sync
umount root
e2fsck -fn "$dev"
echo ZUNO_R2_REBUILT
