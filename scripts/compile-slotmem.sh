#!/bin/bash
set -euo pipefail
mount -t devtmpfs dev /dev
mountpoint -q /proc/sys/fs/binfmt_misc || mount -t binfmt_misc binfmt_misc /proc/sys/fs/binfmt_misc
if [[ ! -e /proc/sys/fs/binfmt_misc/qemu-x86_64 ]]; then
    cat /usr/lib/binfmt.d/qemu-x86_64.conf > /proc/sys/fs/binfmt_misc/register
fi
for arch in arm64 amd64; do
    sdk=/var/tmp/zuno-compiler.m4-$arch
    mkdir "$sdk/memory-test"
    cp -R /src/updates-c1-r1/. "$sdk/memory-test/"
    mount --bind /dev "$sdk/dev"
    mount -t proc proc "$sdk/proc"
    chroot "$sdk" sh -ec 'cd /memory-test && cargo test --offline --locked && cargo build --release --offline --locked'
    mkdir /out/"$arch"
    cp "$sdk"/memory-test/target/release/zuno-update "/out/$arch/"
    (cd "/out/$arch"; sha256sum zuno-update >SHA256SUMS)
done
