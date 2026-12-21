#!/bin/bash
set -euo pipefail
arch=$1
out=/alpha/$arch/android-tools
mkdir -p "$out"
modprobe virtio_net
dev=$(ls /sys/class/net | grep -v '^lo$' | head -1)
ip link set "$dev" up
ip addr replace 10.0.2.15/24 dev "$dev"
ip route replace default via 10.0.2.2
work=$(mktemp -d)
mount -t tmpfs -o size=2700M tmpfs "$work"
trap 'umount -R "$work"; rmdir "$work"' EXIT
mkdir "$work"/{base,upper,overlay,root}
r=$work/root
mount -o loop,ro "/mnt/previous/$arch/managed-alpha.squashfs" "$work/base"
mount -t overlay overlay -o "lowerdir=$work/base,upperdir=$work/upper,workdir=$work/overlay" "$r"
# Use Debian's package manager only in this disposable build namespace.
sdk=/var/tmp/zuno-compiler.m4-$arch
if ! test -x "$r/usr/bin/apt-get"; then echo "release root omits apt"; fi
aptroot=$sdk
rm -f "$aptroot/etc/resolv.conf"
printf 'nameserver 10.0.2.3\n' > "$aptroot/etc/resolv.conf"
install -m644 /alpha/android/waydroid.gpg "$aptroot/usr/share/keyrings/waydroid.gpg"
cat > "$aptroot/etc/apt/sources.list.d/zuno-android.list" <<'EOF'
deb [signed-by=/usr/share/keyrings/waydroid.gpg] https://repo.waydro.id/ trixie main
EOF
mkdir -p "$aptroot/tmp/zuno-android/archives/partial"
cp "$r/var/lib/dpkg/status" "$aptroot/tmp/zuno-android/status"
chroot "$aptroot" apt-get -o Acquire::Retries=2 -o Acquire::http::Timeout=25 update
chroot "$aptroot" apt-get -y --no-install-recommends --download-only \
   -o Dir::State::status=/tmp/zuno-android/status -o Dir::Cache::archives=/tmp/zuno-android/archives install waydroid
cp "$aptroot"/tmp/zuno-android/archives/*.deb "$out/"
( cd "$out"; sha256sum *.deb > SHA256SUMS )
echo "ANDROID_TOOLS_FETCHED $arch"
