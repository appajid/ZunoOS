#!/bin/sh
set -eu
sdk=/var/tmp/zuno-compiler.m4-arm64
for a in arm64 amd64;do
 cmp "$sdk/kernel734-out-$a/.config" "build/kernel-7.3.4-$a/config"
 cmp "$sdk/kernel734-package-$a/boot/config-7.3.4-zuno-m12" "build/kernel-7.3.4-$a/config"
 sha256sum "build/kernel-7.3.4-$a/config" "$sdk/zuno-kernel734/Makefile"
 echo M12_CONFIG_MATCHES_ACTUAL_BUILD_AND_PACKAGE "$a"
done
