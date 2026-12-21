#!/bin/sh
set -eu
E=evidence/m12-k734r2
for a in arm64 amd64;do
 until [ -f "$E/$a-finish-m12-k734r2-live.exit" ];do sleep 2;done
 [ "$(cat "$E/$a-finish-m12-k734r2-live.exit")" = 0 ]
 d=$(mktemp -d)
 for pair in zuno-shell:zuno-settings zuno-controls:zuno-controls zuno-unlock:zuno-unlock;do
  target=${pair%:*};baseline=${pair#*:}
  unsquashfs -cat "build/m12-k734r2-$a/root-v1.squashfs" "usr/lib/zunoos/$target" > "$d/$target"
  reference="build/m11-native-bins-$a/$baseline"
  if [ "$a" = arm64 ] && [ "$target" = zuno-controls ];then reference=build/m11-final-bin-arm64/zuno-controls;fi
  cmp "$d/$target" "$reference"
  sha256sum "$d/$target"
 done
 unsquashfs -cat "build/m12-k734r2-$a/root-v1.squashfs" usr/lib/zunoos/m9-test-agent > "$d/agent"
 cmp "$d/agent" tests/m12/agent.sh
 rm -rf "$d"
 echo M12_INSTALLED_NATIVE_BYTES_MATCH_M11 "$a"
done
