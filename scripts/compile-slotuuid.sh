#!/bin/bash
set -euo pipefail
mount -t devtmpfs dev /dev
mountpoint -q /proc/sys/fs/binfmt_misc || mount -t binfmt_misc binfmt_misc /proc/sys/fs/binfmt_misc
if [[ ! -e /proc/sys/fs/binfmt_misc/qemu-x86_64 ]]; then
    cat /usr/lib/binfmt.d/qemu-x86_64.conf > /proc/sys/fs/binfmt_misc/register
fi
for arch in arm64 amd64; do
    sdk=/var/tmp/zuno-compiler.m4-$arch
    mkdir "$sdk/uuid-build"
    cp -R /src/installer/. "$sdk/uuid-build/"
    mount --bind /dev "$sdk/dev"
    mount -t proc proc "$sdk/proc"
    chroot "$sdk" sh -ec 'cd /uuid-build && cargo test --offline --locked && cargo build --release --offline --locked --bin zuno-install --example uuid-check'
    mkdir /out/"$arch"
    cp "$sdk"/uuid-build/target/release/zuno-install "/out/$arch/"
    cp "$sdk"/uuid-build/target/release/examples/uuid-check "/out/$arch/"
    (cd "/out/$arch"; sha256sum zuno-install uuid-check >SHA256SUMS)
done
