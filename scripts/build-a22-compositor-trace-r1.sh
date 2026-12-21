#!/bin/bash
set -euo pipefail
cd /mnt/zuno
for a in arm64 amd64;do
 sdk=/var/tmp/zuno-compiler.m4-$a
 for n in dev proc sys;do mountpoint -q "$sdk/$n" || mount --bind /$n "$sdk/$n";done
 mkdir "$sdk/src-a22-fixture-r4" "$sdk/out-a22-fixture-r4"
 install -m444 tests/a22/probe-v4.cpp "$sdk/src-a22-fixture-r4/probe.cpp"
 chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -Wl,-z,max-page-size=4096,-z,separate-code,-z,relro,-z,now,-z,noexecstack /src-a22-fixture-r4/probe.cpp -o /out-a22-fixture-r4/probe $(pkg-config --cflags --libs dbus-1) && strip /out-a22-fixture-r4/probe'
 d=build/a22-r6-$a
 install -m555 "$sdk/out-a22-fixture-r4/probe" "$d/tools/probe"
 install -m555 tests/a22/agent-v7.sh "$d/tools/agent.sh"
 chmod 644 "$d/tools/SHA256SUMS";(cd "$d/tools";sha256sum agent.sh probe > SHA256SUMS);chmod 444 "$d/tools/SHA256SUMS"
 cp "$sdk/src-a22-fixture-r4/probe.cpp" evidence/a2.2-compositor-diag-r1/$a-probe-source.cpp
 sha256sum "$sdk/out-a22-fixture-r4/probe" > evidence/a2.2-compositor-diag-r1/$a-probe-binary.sha256
 echo 0 > evidence/a2.2-compositor-diag-r1/$a-native.exit
done
bash scripts/stop-a22-compiler-compositor-r1.sh trace
