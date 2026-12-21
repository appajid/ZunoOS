#!/bin/bash
set -euo pipefail
arch=$1 w=$2 out=$3 sdk=$4 app=${5:-mousepad}
repo=/mnt/zuno
src_pin=/mnt/previous/root.sha256
if [ "$arch" = arm64 ]; then src_pin=/mnt/arm-root/root.sha256; fi
if [[ "$app" != mousepad ]]; then src_pin="$6/update-manifest.raucm"; fi
(cd "$out" && sha256sum -c "$app.sha256")
# A resumed two-architecture run may already have a verified root.
inputs=$(
    cd "$repo"
    { find hardware-native controls/src -type f | sort | xargs sha256sum
      sha256sum controls/Cargo.* scripts/build-native-editor{,-root}.sh config/app-profiles/{native-mousepad,zuno-mousepad*.service,zuno-native-editor@.service,zuno-net*.service,zuno-gnumeric*.service,zuno-abiword*.service,zuno-drawing*.service,zuno-geany*.service,zuno-xarchiver*.service}
      (cd "$w/base/usr/lib/zunoos" && sha256sum zuno-shell zuno-controls)
      cat "$out/$app.sha256" "$src_pin"
    } | sha256sum | cut -d' ' -f1
)
if [ -f "$out/root.sha256" ]; then
    test "$(cat "$out/root-inputs.sha256")" = "$inputs"
    (cd "$out" && sha256sum -c root.sha256)
    echo "NATIVE_EDITOR_ROOT_OK $arch"
    exit
fi
mount -t overlay overlay -o "lowerdir=$w/base,upperdir=$w/upper,workdir=$w/overlay" "$w/root"
# Each compiler directory is private to this disposable builder snapshot.
mkdir "$sdk/tmp/native-editor-shell" "$sdk/tmp/native-editor-controls"
cp -R "$repo/hardware-native/." "$sdk/tmp/native-editor-shell/"
cp -R "$repo/controls/." "$sdk/tmp/native-editor-controls/"
chroot "$sdk" sh -ec 'cd /tmp/native-editor-controls && cargo test --offline --locked && cargo build --release --offline --locked'
chroot "$sdk" sh -ec 'cd /tmp/native-editor-shell && sh build.sh . /tmp/native-editor-out'
lib="$w/root/usr/lib/zunoos"
install -m755 "$sdk/tmp/native-editor-out/zuno-settings" "$lib/zuno-shell"
install -m755 "$sdk/tmp/native-editor-controls/target/release/zuno-controls" "$lib/zuno-controls"
install -m755 "$repo/config/app-profiles/native-mousepad" "$lib/native-mousepad"
printf '%s %s\n' "$(cut -d' ' -f1 "$out/$app.sha256")" "$(stat -c %s "$out/$app.squashfs")" > "$lib/$app.pin"
units=(zuno-mousepad.service zuno-mousepad-pack.service zuno-native-editor@.service)
if [[ "$app" == net ]]; then units+=(zuno-net.service zuno-net-pack.service zuno-net-package@.service); fi
if [[ "$app" == gnumeric || "$app" == abiword || "$app" == drawing || "$app" == geany || "$app" == xarchiver ]]; then units+=("zuno-$app.service" "zuno-$app-pack.service" "zuno-$app-package@.service"); fi
for unit in "${units[@]}"; do install -m644 "$repo/config/app-profiles/$unit" "$w/root/etc/systemd/system/$unit"; done
test ! -e "$out/root.squashfs"
mksquashfs "$w/root" "$out/root.tmp" -comp gzip -Xcompression-level 1 -processors 2 -noappend -no-progress >/dev/null
mkdir "$w/check"
mount -o ro,loop "$out/root.tmp" "$w/check"
for f in zuno-shell zuno-controls "$app.pin" native-mousepad; do cmp "$lib/$f" "$w/check/usr/lib/zunoos/$f"; done
umount "$w/check"
mv "$out/root.tmp" "$out/root.squashfs"
printf '%s\n' "$inputs" > "$out/root-inputs.sha256"
(cd "$out" && sha256sum root.squashfs > root.sha256.tmp && mv root.sha256.tmp root.sha256)
echo "NATIVE_EDITOR_ROOT_OK $arch"
