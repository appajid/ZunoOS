#!/bin/sh
set -eu
[ "$(cat evidence/m11/translation-r2-preparation.exit)" = 0 ]
L=$(losetup --find --show build/m11-translation-r2-arm64/rootfs.ext4);r=$(mktemp -d)
trap 'mountpoint -q "$r" && umount "$r" || :;losetup -d "$L";rmdir "$r"' EXIT
mount "$L" "$r"
install -m644 tests/m11/zuno-m11-translation.service "$r/etc/systemd/system/"
python3 - "$r" <<'PY'
from pathlib import Path
import sys
p=Path(sys.argv[1])/'usr/lib/zunoos/m11-test-agent';s=p.read_text();assert s.count('  echo M11_TRANSLATION_DIAGNOSTICS_END;')==1
s=s.replace('  echo M11_TRANSLATION_DIAGNOSTICS_END;', '''  alive=0;for p in /proc/[0-9]*;do u=$(awk '/^Uid:/{print $2}' "$p/status" 2>/dev/null || :);if [ "$u" = 984 ];then echo M11_TRANSLATION_PROCESS pid=${p##*/};alive=1;fi;done
  [ "$alive" != 0 ] || echo M11_TRANSLATION_ZERO_PROCESSES
  echo M11_TRANSLATION_DIAGNOSTICS_END;''');p.write_text(s)
PY
systemd-analyze --root="$r" verify zuno-m11-translation.service
sync -f "$r";umount "$r";e2fsck -fn "$L"
