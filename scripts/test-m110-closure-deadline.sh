#!/bin/sh
set -eu
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
for arch in arm64 amd64;do
 sdk=/var/tmp/zuno-compiler.m4-$arch
 cp "$repo/tests/m10.5/deadline.cpp" "$sdk/tests-m110-closure/deadline.cpp"
 chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m110-closure /tests-m110-closure/deadline.cpp /src-hardware-m110-closure/desktop.cpp -o /out-m110-closure/deadline-test $(pkg-config --cflags --libs cairo)'
done
chroot /var/tmp/zuno-compiler.m4-arm64 /out-m110-closure/deadline-test > "$repo/evidence/m10-closure/arm64-deadline.log" 2>&1 &
pid=$!
chroot /var/tmp/zuno-compiler.m4-amd64 /out-m110-closure/deadline-test > "$repo/evidence/m10-closure/amd64-deadline.log" 2>&1
wait "$pid"
echo M110_BOTH_DEADLINES_PASS
