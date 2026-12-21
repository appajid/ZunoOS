#!/bin/bash
set -euo pipefail
mount -t devtmpfs dev /dev
mountpoint -q /proc/sys/fs/binfmt_misc || mount -t binfmt_misc binfmt_misc /proc/sys/fs/binfmt_misc
if [[ ! -e /proc/sys/fs/binfmt_misc/qemu-x86_64 ]]; then
    cat /usr/lib/binfmt.d/qemu-x86_64.conf > /proc/sys/fs/binfmt_misc/register
fi
for arch in arm64 amd64; do
    sdk=/var/tmp/zuno-compiler.m4-$arch
    mkdir "$sdk/storage-build"
    cp -R /src/{installer,rescue,provisioning} "$sdk/storage-build/"
    mount --bind /dev "$sdk/dev"
    mount -t proc proc "$sdk/proc"
    chroot "$sdk" sh -ec 'cd /storage-build
        for pkg in installer rescue; do
            (cd "$pkg" && cargo test --offline && cargo build --release --offline)
        done
        g++ -std=c++17 -Os -Wall -Wextra -Werror -s provisioning/main.cpp -o zuno-provision-core'
    mkdir /out/"$arch"
    cp "$sdk"/storage-build/{installer/target/release/zuno-install,rescue/target/release/zuno-rescue,zuno-provision-core} "/out/$arch/"
    (cd "/out/$arch"; sha256sum zuno-install zuno-provision-core zuno-rescue >SHA256SUMS)
done
