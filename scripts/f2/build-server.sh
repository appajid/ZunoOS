#!/bin/bash
set -eu
cd /build-f2/src
if ! test -f ../process.orig; then cp server/process.c ../process.orig; fi
sed 's@process->sigkill_delay >= TICKS_PER_SEC / 2@process->sigkill_delay >= 8 * TICKS_PER_SEC@' ../process.orig >server/process.c
diff -u --label a/server/process.c --label b/server/process.c ../process.orig server/process.c >/f2/exit-grace.patch || test "$?" = 1
test -s /f2/exit-grace.patch
mkdir -p ../obj
compile_one() {
    clang-19 --target=x86_64-linux-gnu --sysroot=/x64 -O2 -Wno-pragma-pack -fno-strict-aliasing -fshort-wchar -D__WINESRC__ -D_REENTRANT -D__WINE_SERVER__ -DBINDIR='"/usr/lib/wine"' -DDATADIR='"/usr/share"' -I../b/include -Iinclude -c "$1" -o "../obj/$(basename "$1" .c).o"
}
export -f compile_one
printf '%s\n' server/*.c | xargs -P3 -n1 bash -c 'compile_one "$1"' f2
clang-19 --target=x86_64-linux-gnu --sysroot=/x64 -fuse-ld=lld -Wl,-z,relro,-z,now -o ../wineserver64 ../obj/*.o -lpthread -lrt
llvm-strip-19 ../wineserver64
file ../wineserver64
sha256sum ../wineserver64
cp ../wineserver64 /f2/
