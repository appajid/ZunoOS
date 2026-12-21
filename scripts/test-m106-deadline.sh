#!/bin/sh
set -eu
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
for arch in arm64 amd64;do
 sdk=/var/tmp/zuno-compiler.m4-$arch
 cp "$repo/tests/m10.5/deadline.cpp" "$sdk/tests-m106/deadline.cpp"
 chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m106 /tests-m106/deadline.cpp /src-hardware-m106/desktop.cpp -o /out-m106/deadline-test $(pkg-config --cflags --libs cairo)'
done
chroot /var/tmp/zuno-compiler.m4-arm64 /out-m106/deadline-test > "$repo/evidence/m10.6/arm64-deadline.log" 2>&1 &
pid=$!
chroot /var/tmp/zuno-compiler.m4-amd64 /out-m106/deadline-test > "$repo/evidence/m10.6/amd64-deadline.log" 2>&1
wait "$pid"
echo M106_BOTH_DEADLINES_PASS
