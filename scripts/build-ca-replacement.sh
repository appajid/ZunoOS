#!/bin/bash
set -euo pipefail
umask 077
arch=$1
case "$arch" in arm64|amd64) ;; *) exit 2;; esac
base=build/a33-ca-replacement-r1
out="$base/$arch"
sdk="/var/tmp/zuno-compiler.m4-$arch"
mkdir "$out" "$out/bundles" "$sdk/out-ca-replacement"
cp trust/main.cpp "$sdk/out-ca-replacement/trust.cpp"
for role in update rescue; do
    flags=()
    if [ "$role" = rescue ]; then flags+=(-DZUNO_RESCUE_VERIFIER -Wno-unused-function); fi
    chroot "$sdk" sh -c "c++ -std=c++20 -Os -Wall -Wextra -Werror -Wl,-z,max-page-size=4096,-z,separate-code,-z,relro,-z,now,-z,noexecstack -DTARGET_ARCH=\\\"$arch\\\" -DZUNO_CA_REPLACEMENT ${flags[*]} /out-ca-replacement/trust.cpp -o /out-ca-replacement/verify-$role \$(pkg-config --cflags --libs openssl)"
    install -m755 "$sdk/out-ca-replacement/verify-$role" "$out/verify-$role"
done
ephemeral=$(mktemp -d /var/tmp/zuno-ca-construction-XXXXXX)
temp=$(mktemp -d)
cleanup() {
    rm -rf -- "$ephemeral"
    if mountpoint -q "$temp"; then umount "$temp"; fi
    rmdir "$temp"
}
trap cleanup EXIT
openssl genpkey -quiet -algorithm RSA -pkeyopt rsa_keygen_bits:4096 -out "$ephemeral/key.pem"
openssl req -new -x509 -days 3 -sha256 -key "$ephemeral/key.pem" -subj '/CN=ZunoOS CA test construction only' -out "$ephemeral/cert.pem"
install -m644 "$ephemeral/cert.pem" "$out/construction-cert.pem"
mount -t tmpfs -o size=1900M tmpfs "$temp"
root="$temp/root"
unsquashfs -no-progress -processors 2 -d "$root" "build/a33-convergence-r1/$arch/retired.squashfs" >/dev/null
trust="$root/usr/lib/zunoos/trust"
install -d -m755 "$trust/bootstrap"
for name in ca.pem crl.pem; do install -m644 "$base/public/bootstrap/$name" "$trust/bootstrap/$name"; done
sha256sum "$base/public/new-update/keyring.pem" | cut -d' ' -f1 > "$trust/bootstrap/next-policy.sha256"
chmod 644 "$trust/bootstrap/next-policy.sha256"
install -m755 "$out/verify-update" "$root/usr/lib/zunoos/zuno-trust"
install -m755 tests/ca-replacement-agent.sh "$root/usr/lib/zunoos/abqa-agent"
for phase in old new; do
    for name in ca.pem crl.pem keyring.pem; do
        install -m644 "$base/public/$phase-update/$name" "$trust/update/$name"
    done
    printf '%s\n' "$phase" > "$trust/update/phase"
    if [ "$phase" = new ]; then printf '1.3.0\n' > "$root/usr/lib/zunoos/system-version"; fi
    mksquashfs "$root" "$out/$phase.squashfs" -comp gzip -Xcompression-level 1 -b 131072 -processors 2 -noappend -no-progress >/dev/null
    echo "CA_REPLACEMENT_ROOT_BUILT $arch $phase"
done
mkdir "$temp/content"
cp "$out/new.squashfs" "$temp/content/rootfs.squashfs"
cat > "$temp/content/manifest.raucm" <<EOF
[update]
compatible=zunoos-c1-$arch-qualification-update
version=1.3.0
[bundle]
format=verity
[image.rootfs]
filename=rootfs.squashfs
EOF
rauc bundle --cert="$ephemeral/cert.pem" --key="$ephemeral/key.pem" "$temp/content" "$out/new.construction.raucb"
echo "CA_REPLACEMENT_TARGET_READY $arch"
