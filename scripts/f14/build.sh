#!/bin/bash
set -euo pipefail
trap 'echo BUILD_FAILED_LINE_$LINENO' ERR
test "$(cat /sys/block/vdb/serial)" = f14-preview
test "$(blkid -s PARTLABEL -o value /dev/vdb4)" = ZUNO_ROOT_A
test "$(sha256sum /dev/vdb4 | cut -d" " -f1)" = "$1"
sdk=/var/tmp/zuno-compiler.m4-arm64
stage=$(mktemp -d "$sdk/tmp/f14.XXXXXXXX")
work=${stage#"$sdk"}
cp -R /input/controls /input/hardware-native "$stage/"
chroot "$sdk" sh -ec "cd $work/controls; cargo test --offline --locked; cargo build --offline --release --locked; cd $work/hardware-native; sh build.sh . $work/out"
mkdir /run/f14
mount -t tmpfs -o size=1G tmpfs /run/f14
cd /run/f14
mkdir lower upper merged work check
mount -t squashfs -o ro /dev/vdb4 lower
chmod --reference=lower upper
mount -t overlay overlay -o "lowerdir=$PWD/lower,upperdir=$PWD/upper,workdir=$PWD/work" merged
lib=merged/usr/lib/zunoos
grep -q 'F8 ARM64 development preview' "$lib/f8-preview"
grep -q '^99bcab9c465461ab9c6c7acf151308e93ad3efcea8c9ec26265f29b238ec3cba 244355072$' "$lib/fex-wine.pin"
mv "$lib/f8-preview" "$lib/f14-preview"
echo 'F14 unsigned ARM64 development preview' >"$lib/f14-preview"
install -m755 "$stage/controls/target/release/zuno-controls" "$lib/zuno-controls"
install -m755 "$stage/out/zuno-settings" "$lib/zuno-shell"
for dir in "$lib/settings" merged/usr/share/zuno/sample-bundle;do
  test -f "$dir/zuno-settings"
  install -m755 "$stage/out/zuno-settings" "$dir/zuno-settings"
  hash=$(sha256sum "$dir/zuno-settings"|cut -d' ' -f1)
  sed -i "s/^sha256=.*/sha256=$hash/" "$dir/manifest"
  grep -qx "sha256=$hash" "$dir/manifest"
done
install -m755 /input/editor "$lib/f14-editor"
cp -R /input/editor-files "$lib/f14-editor-files"
chmod -R a+rX "$lib/f14-editor-files"
install -m644 /input/zuno-npp@.service merged/etc/systemd/system/
sha256sum "$lib"/{zuno-shell,zuno-controls,f14-editor}
mksquashfs merged /out/preview.squashfs -comp gzip -Xcompression-level 1 -processors 3 -noappend -no-progress > /dev/null
mount -o loop,ro /out/preview.squashfs check
diff -qr --no-dereference merged check
cmp "$lib/fex-wine.pin" check/usr/lib/zunoos/fex-wine.pin
sha256sum /out/preview.squashfs
size=$(stat -c %s /out/preview.squashfs)
test "$size" -lt "$(blockdev --getsize64 /dev/vdb4)"
umount check merged lower
dd if=/out/preview.squashfs of=/dev/vdb4 bs=4M conv=notrunc,fsync status=none
cmp -n "$size" /out/preview.squashfs /dev/vdb4
sync
sha256sum /dev/vdb4
