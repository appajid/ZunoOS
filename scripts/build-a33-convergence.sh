#!/bin/bash
set -euo pipefail
umask 077
base=build/a33-convergence-r1
arch=$1
case "$arch" in arm64|amd64) ;; *) exit 2;; esac
out="$base/$arch"
mkdir "$out" "$out/bundles"
ephemeral=$(mktemp -d /var/tmp/a33-construction-XXXXXX)
temp=$(mktemp -d)
cleanup() {
    rm -rf -- "$ephemeral"
    if mountpoint -q "$temp"; then umount "$temp"; fi
    rmdir "$temp"
}
trap cleanup EXIT
openssl genpkey -quiet -algorithm RSA -pkeyopt rsa_keygen_bits:4096 -out "$ephemeral/key.pem"
openssl req -new -x509 -sha256 -days 3 -key "$ephemeral/key.pem" -subj '/CN=A33 construction only' -out "$ephemeral/cert.pem"
install -m644 "$ephemeral/cert.pem" "$out/construction-cert.pem"
mount -t tmpfs -o size=1900M tmpfs "$temp"
unsquashfs -no-progress -processors 2 -d "$temp/root" "build/c1-r2-$arch/qa-a.squashfs" >/dev/null
root="$temp/root"
policy="$root/usr/lib/zunoos/trust/update"
install -m755 tests/a33-convergence-agent.sh "$root/usr/lib/zunoos/abqa-agent"
for phase in overlap retired; do
    for name in ca.pem crl.pem keyring.pem; do
        install -m644 "$base/public/update/$phase/$name" "$policy/$name"
    done
    printf '%s\n' "$phase" > "$policy/phase"
    if [ "$phase" = retired ]; then
        printf '1.2.0\n' > "$root/usr/lib/zunoos/system-version"
    fi
    mksquashfs "$root" "$out/$phase.squashfs" -comp gzip -Xcompression-level 1 -b 131072 -processors 2 -noappend -no-progress >/dev/null
    echo "A33_ROOT_BUILT $arch $phase"
done
# A builder-local throwaway key creates only the container. Actual authorization
# is signed on the host and no admission key is exported to this builder.
mkdir "$temp/content"
cp "$out/retired.squashfs" "$temp/content/rootfs.squashfs"
cat > "$temp/content/manifest.raucm" <<EOF
[update]
compatible=zunoos-c1-$arch-qualification-update
version=1.2.0
[bundle]
format=verity
[image.rootfs]
filename=rootfs.squashfs
EOF
rauc bundle --cert="$ephemeral/cert.pem" --key="$ephemeral/key.pem" "$temp/content" "$out/retired.construction.raucb"

sdk="/var/tmp/zuno-compiler.m4-$arch"
mkdir "$sdk/out-a33-convergence"
cp trust/main.cpp "$sdk/out-a33-convergence/trust.cpp"
chroot "$sdk" sh -c "c++ -std=c++20 -Os -Wall -Wextra -Werror -Wno-unused-function -DTARGET_ARCH=\\\"$arch\\\" -DZUNO_RESCUE_VERIFIER /out-a33-convergence/trust.cpp -o /out-a33-convergence/zuno-rescue-verify \$(pkg-config --cflags --libs openssl)"
install -m755 "$sdk/out-a33-convergence/zuno-rescue-verify" "$out/zuno-rescue-verify"
echo "A33_TARGET_BUILD_COMPLETE $arch"
