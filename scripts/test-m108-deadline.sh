#!/bin/sh
set -eu
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
for arch in arm64 amd64;do
 sdk=/var/tmp/zuno-compiler.m4-$arch
 cp "$repo/tests/m10.5/deadline.cpp" "$sdk/tests-m108/deadline.cpp"
 chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m108 /tests-m108/deadline.cpp /src-hardware-m108/desktop.cpp -o /out-m108/deadline-test $(pkg-config --cflags --libs cairo)'
done
chroot /var/tmp/zuno-compiler.m4-arm64 /out-m108/deadline-test > "$repo/evidence/m10.8/arm64-deadline.log" 2>&1 &
pid=$!
chroot /var/tmp/zuno-compiler.m4-amd64 /out-m108/deadline-test > "$repo/evidence/m10.8/amd64-deadline.log" 2>&1
wait "$pid"
echo M108_BOTH_DEADLINES_PASS
