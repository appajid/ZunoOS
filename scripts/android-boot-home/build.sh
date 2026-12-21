#!/bin/sh
# Sign a QEMU-only test APK with a throwaway Android key in private scratch.
set -eu
umask 077
test "$#" = 1 && test ! -e "$1"
out=$1
here=$(CDPATH= cd -- "$(dirname "$0")" && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
sdk=${ANDROID_HOME:-"$HOME/Library/Android/sdk"}
tools="$sdk/build-tools/35.0.0"
platform="$sdk/platforms/android-34/android.jar"
export JAVA_HOME=${JAVA_HOME:-/opt/homebrew/opt/openjdk/libexec/openjdk.jdk/Contents/Home}
mkdir "$work/classes" "$work/dex"
"$JAVA_HOME/bin/javac" -source 8 -target 8 -bootclasspath "$platform" -d "$work/classes" "$here/Home.java"
"$tools/d8" --min-api 29 --lib "$platform" --output "$work/dex" "$work/classes/org/zunoos/qemu/home/Home.class"
"$tools/aapt2" link -I "$platform" --manifest "$here/AndroidManifest.xml" -o "$work/app.apk"
(cd "$work/dex" && zip -q -0 "$work/app.apk" classes.dex)
"$tools/zipalign" 4 "$work/app.apk" "$work/aligned.apk"
"$JAVA_HOME/bin/keytool" -genkeypair -noprompt -alias qemu -keyalg RSA -keysize 2048 -validity 30 -dname 'CN=ZunoOS QEMU experiment' -storepass isolated-trial -keystore "$work/test.p12"
"$tools/apksigner" sign --ks "$work/test.p12" --ks-pass pass:isolated-trial --v4-signing-enabled false --out "$work/signed.apk" "$work/aligned.apk"
"$tools/apksigner" verify --verbose "$work/signed.apk"
cp "$work/signed.apk" "$out"
