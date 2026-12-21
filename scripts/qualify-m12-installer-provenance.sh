#!/bin/sh
set -eu
for a in arm64 amd64;do
 sdk=/var/tmp/zuno-compiler.m4-$a;src=$sdk/src-installer-m12-r12
 for n in src/main.rs Cargo.toml Cargo.lock .cargo/config.toml;do cmp "installer/$n" "$src/$n";done
 cmp "build/m12-bin-$a/zuno-install" "$src/target/release/zuno-install"
 chroot "$sdk" sh -c 'cd /src-installer-m12-r12 && cargo test --locked --offline'
 sha256sum "installer/src/main.rs" "build/m12-bin-$a/zuno-install"
 echo M12_INSTALLER_NATIVE_PROVENANCE_PASS "$a"
done
