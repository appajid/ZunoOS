#!/usr/bin/env bash
# Run in a synced LineageOS 20 tree with Waydroid's product adaptations applied.
set -eo pipefail
case "${1:-}" in
    amd64) product=lineage_waydroid_x86_64 ;;
    arm64) product=lineage_waydroid_arm64_only ;;
    *) echo "Usage: $0 {amd64|arm64} OUTPUT_DIRECTORY" >&2; exit 2 ;;
esac
out=$(realpath -m "${2:?Output directory required}")
test ! -e "$out/system.img"
script_dir=$(dirname "$(realpath "$0")")
patch="$script_dir/../config/app-profiles/lineage-20-systemui-empty-appops.patch"
if [[ ! -f "$patch" ]]; then patch="$script_dir/source-inputs/lineage-20-systemui-empty-appops.patch"; fi
patch=$(realpath "$patch")
test -f build/envsetup.sh && test -d frameworks/base
if git -C frameworks/base apply --check "$patch"; then
    git -C frameworks/base apply "$patch"
else
    git -C frameworks/base apply --reverse --check "$patch"
fi
launcher_patch="$(dirname "$patch")/lineage-20-launcher-empty-running-tasks.patch"
test -s "$launcher_patch"
if git -C packages/apps/Trebuchet apply --check "$launcher_patch"; then
    git -C packages/apps/Trebuchet apply "$launcher_patch"
else
    git -C packages/apps/Trebuchet apply --reverse --check "$launcher_patch"
fi
mkdir -p "$out"
repo manifest -r -o "$out/source-manifest.xml"
git -C frameworks/base diff -- packages/SystemUI/src/com/android/systemui/appops/AppOpsControllerImpl.java > "$out/systemui-source.diff"
git -C packages/apps/Trebuchet diff -- quickstep/src/com/android/quickstep/SystemUiProxy.java > "$out/launcher-source.diff"
source build/envsetup.sh
lunch "${product}-userdebug"
test "$(get_build_var PLATFORM_SDK_VERSION)" = 33
m -j"${ZUNO_BUILD_JOBS:-4}" systemimage apksigner
product_out=$(get_build_var PRODUCT_OUT)
host_out=$(get_build_var HOST_OUT_EXECUTABLES)
# Verify the actual release artifact. LineageOS 20 Waydroid generates raw ext4 images.
tmp=$(mktemp -d "$out/.verify.XXXXXX")
trap 'rm -f "$tmp/SystemUI.apk" "$tmp/system.img"; rmdir "$tmp"' EXIT
cp --sparse=always "$product_out/system.img" "$tmp/system.img"
(cd "$tmp" && debugfs -R 'dump /system/system_ext/priv-app/SystemUI/SystemUI.apk SystemUI.apk' system.img)
test -s "$tmp/SystemUI.apk"
"$host_out/apksigner" verify --print-certs "$tmp/SystemUI.apk" > "$out/systemui-certificate.txt"
grep -Fxq 'Signer #1 certificate SHA-256 digest: c8a2e9bccf597c2fb6dc66bee293fc13f2fc47ec77bc6b2b0d52c11f51192ab8' "$out/systemui-certificate.txt"
apk_digest=$(sha256sum "$tmp/SystemUI.apk" | cut -d' ' -f1)
test "$apk_digest" != cfd004cabd71e43930b584faf2f754cbbee9c1febe5ea3e0a142e3400537ea26
printf '%s  SystemUI.apk\n' "$apk_digest" > "$out/systemui.sha256"
(cd "$tmp" && sha256sum system.img) > "$out/system.sha256"
mv "$tmp/system.img" "$out/system.img"
