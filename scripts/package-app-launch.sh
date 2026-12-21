#!/bin/bash
set -euo pipefail
arch=$1
base=/alpha/r8/$arch
out=/alpha/r9/$arch
if [[ ${2:-} = status ]]; then base=/alpha/r9/$arch; out=/alpha/r10/$arch; fi
if [[ ${2:-} = cold ]]; then base=/alpha/r10/$arch; out=/alpha/r11/$arch; fi
mkdir -p "$out"
work=$(mktemp -d)
mount -t tmpfs -o size=500M tmpfs "$work"
trap 'umount -R "$work"; rmdir "$work"' EXIT
mkdir "$work"/{lower,merged,upper,owork}
mount -o loop,ro "$base/root.squashfs" "$work/lower"
mount -t overlay overlay -o "lowerdir=$work/lower,upperdir=$work/upper,workdir=$work/owork" "$work/merged"
install -m755 /mnt/zuno/config/app-profiles/start-android-settings "$work/merged/usr/lib/zunoos/"
if [[ ${2:-} = status ]]; then
    sdk=/var/tmp/zuno-compiler.m4-$arch
    mkdir -p "$sdk/src-app-launch-fix"
    cp -R /mnt/zuno/hardware-native/. "$sdk/src-app-launch-fix/"
    chroot "$sdk" sh -ec 'cd /src-app-launch-fix && sh build.sh . /out-app-launch-fix'
    install -m755 "$sdk/out-app-launch-fix/zuno-settings" "$work/merged/usr/lib/zunoos/zuno-shell"
fi
for platform in android windows; do ln -sf "../../r3/$arch/$platform.squashfs" "$out/$platform.squashfs"; done
mksquashfs "$work/merged" "$out/root.tmp" -comp gzip -Xcompression-level 1 -processors 2 -noappend -no-progress >/dev/null
mv "$out/root.tmp" "$out/root.squashfs"
(cd "$out" && sha256sum root.squashfs windows.squashfs android.squashfs > candidate.tmp && mv candidate.tmp candidate.sha256)
echo "APP_LAUNCH_ROOT_BUILT $arch"
