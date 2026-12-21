#!/bin/bash
# In the disposable compiler overlay only. Use the existing kernel tree and symbol versions.
set -eu
sdk=/var/tmp/zuno-compiler.m4-arm64
out=$sdk/kernel734-out-arm64
mountpoint -q "$sdk/proc" || mount -t proc proc "$sdk/proc"
echo "33322688fe3b5c07f6ade73090d62524933d8f94386d8af2c4ce659b1520db1f  /f1/target.config" | sha256sum -c -
cmp "$out/Module.symvers" /f1/Module.symvers
cp /f1/target.config "$out/.config"
chroot "$sdk" /zuno-kernel734/scripts/config --file /kernel734-out-arm64/.config -m ZRAM -e ZRAM_BACKEND_ZSTD -e ZRAM_BACKEND_LZO -e ZRAM_DEF_COMP_LZORLE
kmake() {
  chroot "$sdk" make -s -C /zuno-kernel734 O=/kernel734-out-arm64 ARCH=arm64 LLVM=-19 -j3 "$@"
}
kmake olddefconfig
grep ZRAM "$out/.config"
kmake modules_prepare
kmake drivers/block/zram/zram.ko
cp "$out/drivers/block/zram/zram.ko" /f1/
cp "$out/.config" /f1/module.config
modinfo /f1/zram.ko | head -14
sha256sum /f1/zram.ko
echo F1_MODULE_READY
