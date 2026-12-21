#!/bin/bash
set -euo pipefail
a=$1;sdk=/var/tmp/zuno-compiler.m4-$a
mkdir "$sdk/src-m146-r4" "$sdk/out-m146-r4"
cp tests/m146/notify-owner-r4.cpp "$sdk/src-m146-r4/"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -flto -fno-exceptions -fno-rtti -Wl,-z,max-page-size=4096,-z,separate-code,-z,relro,-z,now -Wall -Wextra -Werror /src-m146-r4/notify-owner-r4.cpp -o /out-m146-r4/notify-owner $(pkg-config --cflags --libs dbus-1); strip /out-m146-r4/notify-owner'
install -m755 "$sdk/out-m146-r4/notify-owner" build/m146-r4-$a/notify-owner
chroot "$sdk" readelf -W -l /out-m146-r4/notify-owner > evidence/m14.6-r4/$a-owner-elf.txt
test "$(stat -c %s build/m146-r4-$a/notify-owner)" -le 65536
