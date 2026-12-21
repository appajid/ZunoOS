#!/bin/sh
set -eu
arch=$1;out=build/m11-probe-$arch;disk=$out/rootfs.ext4;[ "$arch" != amd64 ] || disk=$out/zunoos-m8-thinkpad-bios.img
L=$(losetup --find --show --partscan "$disk");p=$L;[ "$arch" != amd64 ] || p=${L}p1
r=$(mktemp -d);trap 'mountpoint -q "$r" && umount "$r" || :;losetup -d "$L";rmdir "$r"' EXIT
mount "$p" "$r"
if chroot "$r" getent passwd 985;then echo UID_COLLISION;exit 1;fi
chroot "$r" useradd --system --uid 985 --user-group --no-create-home --shell /usr/sbin/nologin zuno-notepad
install -m755 build/m11-r2-bin-$arch/zuno-compat "$r/usr/lib/zunoos/zuno-compat"
install -m644 config/compatibility/zuno-notepad@.service "$r/etc/systemd/system/"
mkdir -p "$r/usr/share/zunoos/compat/notepad"
cp -R cache/m11/notepad-$arch/. "$r/usr/share/zunoos/compat/notepad/"
python3 - "$arch" "$r" <<'PY'
from pathlib import Path
import json,sys
arch=sys.argv[1];r=Path(sys.argv[2]);row=next(x for x in json.loads(Path('evidence/m11/app-inputs.json').read_text()) if x['arch']==arch)
(r/'usr/share/zunoos/compat/notepad/manifest.tsv').write_text(''.join(h+'\t'+n+'\n' for n,h in sorted(row['files'].items())))
PY
chown -R 0:0 "$r/usr/share/zunoos/compat/notepad";chmod -R go-w "$r/usr/share/zunoos/compat/notepad"
install -m755 tests/m11/agent.sh "$r/usr/lib/zunoos/m11-test-agent"
install -m644 tests/m11/zuno-m11-test.service "$r/etc/systemd/system/"
ln -s ../zuno-m11-test.service "$r/etc/systemd/system/multi-user.target.wants/zuno-m11-test.service"
systemd-analyze --root="$r" verify zuno-notepad@prepare.service zuno-m11-test.service
sync -f "$r";umount "$r";e2fsck -fn "$p";echo M11_PROBE_PREPARED "$arch"
