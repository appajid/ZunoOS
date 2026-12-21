#!/bin/bash
set -euo pipefail
arch=$1
case "$arch" in amd64|arm64);; *) exit 64;; esac
inputs=/alpha/$arch
images=/alpha/android/$arch
out=$inputs
if [[ ${2:-} = native ]]; then
    out=/alpha/r3/$arch
    mkdir -p "$out"
    if [[ $arch = arm64 ]]; then images=/alpha/android-native/arm64; fi
fi
work=$(mktemp -d)
mount -t tmpfs -o size=480M tmpfs "$work"
trap 'umount -R "$work"; rmdir "$work"' EXIT
pack=$work/pack
mkdir "$pack"
( cd "$inputs/android-tools"; sha256sum --quiet -c SHA256SUMS )
for pkg in "$inputs"/android-tools/*.deb; do dpkg-deb -x "$pkg" "$pack"; done
# Provide the packaged Python interpreter's generated link, normally installed by postinst.
if ! test -L "$pack/usr/bin/python3"; then ln -s python3.13 "$pack/usr/bin/python3"; fi
install -d "$pack/usr/lib/extension-release.d" "$pack/usr/share/waydroid-extra/images"
printf 'ID=zunoos\nVERSION_ID=0.1.0\n' > "$pack/usr/lib/extension-release.d/extension-release.zuno-android-pack"
for part in system vendor; do
    test -s "$images/$part.img"
    touch "$pack/usr/share/waydroid-extra/images/$part.img"
    mount --bind "$images/$part.img" "$pack/usr/share/waydroid-extra/images/$part.img"
done
# This first offline Android profile uses loopback only inside its network namespace.
net="$pack/usr/lib/waydroid/data/scripts/waydroid-net.sh"
grep -Fx 'USE_LXC_BRIDGE="true"' "$net"
sed -i 's/^USE_LXC_BRIDGE="true"/USE_LXC_BRIDGE="false"/' "$net"
profile="$pack/usr/lib/waydroid/data/configs/config_3"
grep -Fx 'lxc.net.0.type = veth' "$profile"
sed -i '/^lxc.net.0\./d' "$profile"
printf '\nlxc.net.0.type = empty\n' >> "$profile"
python3 /mnt/zuno/config/app-profiles/adjust-waydroid.py "$pack/usr/lib/waydroid" "$pack/usr/lib/waydroid"
mksquashfs "$pack" "$out/android.tmp" -comp gzip -Xcompression-level 1 -processors 2 -noappend -no-progress >/dev/null
mv "$out/android.tmp" "$out/android.squashfs"
sha256sum "$out/android.squashfs" > "$out/android.sha256"
echo "ANDROID_PACK_BUILT $arch"
