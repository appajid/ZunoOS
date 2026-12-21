#!/bin/bash
# Build a resource-only engineering overlay using a fresh disposable APK signer.
set -euo pipefail
dir=$(cd "$(dirname "$0")" && pwd)
out=$1
test ! -e "$out"
sdk=${ANDROID_HOME:-"$HOME/Library/Android/sdk"}
bin="$sdk/build-tools/35.0.0"
w=$(mktemp -d)
trap 'rm -rf "$w"' EXIT
"$bin/aapt2" compile --dir "$dir/res" -o "$w/res.zip"
"$bin/aapt2" link -o "$w/overlay.apk" -I "$sdk/platforms/android-34/android.jar" \
    --manifest "$dir/AndroidManifest.xml" --min-sdk-version 33 --target-sdk-version 33 "$w/res.zip"
"$bin/zipalign" 4 "$w/overlay.apk" "$w/aligned.apk"
pwdfile="$w/pass"
openssl rand -hex 24 >"$pwdfile"
keytool -genkeypair -keystore "$w/test.p12" -storepass:file "$pwdfile" -alias desktop \
    -keyalg RSA -keysize 2048 -validity 3650 -dname 'CN=ZunoOS QEMU resource overlay'
"$bin/apksigner" sign --ks "$w/test.p12" --ks-pass "file:$pwdfile" \
    --v4-signing-enabled false --out "$w/signed.apk" "$w/aligned.apk"
"$bin/apksigner" verify --verbose "$w/signed.apk"
"$bin/aapt2" dump resources "$w/signed.apk" | grep -A 1 'bool/config_checkWallpaperAtBoot'
install -m644 "$w/signed.apk" "$out"
