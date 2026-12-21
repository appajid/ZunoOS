#!/bin/bash
set -euo pipefail
r=/var/tmp/m12-initrd-orderfix
[ ! -e "$r" ];cp -a /var/tmp/m12-initrd-inspect "$r"
rm "$r/scripts/init-bottom/zuno-m12"
install -m755 config/installer/initramfs-bottom "$r/scripts/init-bottom/00-zuno-m12"
python3 - "$r/scripts/init-bottom/ORDER" <<'PY'
from pathlib import Path
import sys
p=Path(sys.argv[1]);s=p.read_text();assert s.index('/udev ')<s.index('/zuno-m12 ')
p.write_text('/scripts/init-bottom/00-zuno-m12 "$@"\n[ -e /conf/param.conf ] && . /conf/param.conf\n/scripts/init-bottom/udev "$@"\n[ -e /conf/param.conf ] && . /conf/param.conf\n')
PY
out=$(readlink -f build/m12-unlock-order-diagnostic-arm64)
(cd "$r";find . -print0|sort -z|cpio --null -o --format=newc --quiet|gzip -1 > "$out/initrd.img")
cp build/m12-r13-stage-arm64/vmlinuz "$out/vmlinuz"
sha256sum "$out/initrd.img" > evidence/m12/unlock-order-diagnostic/initrd.sha256
