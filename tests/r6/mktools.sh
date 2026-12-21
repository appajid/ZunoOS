set -e
cd "$ZUNO_LAB"
for a in amd64 arm64; do
 if [ $a = arm64 ]; then X=aarch64-linux-gnu-g++; T=aarch64-unknown-linux-gnu; else X=g++; T=x86_64-unknown-linux-gnu; fi
 CXX=$X sh src/bootcheck/build.sh $a tools/$a/zuno-bootcheck; echo bootcheck $a
 $X -std=c++20 -Os -Wall -Wextra -Werror -Wno-unused-function -Wl,-z,max-page-size=4096,-z,separate-code,-z,relro,-z,now,-z,noexecstack -DTARGET_ARCH="\"$a\"" -DZUNO_MANAGED_ALPHA -Ikeys src/trust/main.cpp -o tools/$a/zuno-trust -lcrypto; echo trust $a
 for c in updates-r6:zuno-update installer:zuno-install; do d=${c%:*}; b=${c#*:}
  (cd src/$d && CARGO_TARGET_AARCH64_UNKNOWN_LINUX_GNU_LINKER=aarch64-linux-gnu-gcc RUSTC=/usr/bin/rustc-1.85 /usr/bin/cargo-1.85 build --release --offline --target $T --target-dir /tmp/tgt-$d 2>&1 | tail -1; cp /tmp/tgt-$d/$T/release/$b "$ZUNO_LAB"/tools/$a/)
 done
done
