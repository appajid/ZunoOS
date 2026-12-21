#!/bin/sh
set -eu
image=$(readlink -f "$1")
case "$image" in /Volumes/Macintosh\ HD2/ZunoOS/build/m10-ab3-amd64/*.img|/Volumes/Macintosh\ HD2/ZunoOS/build/m10-ab4-amd64/*.img);;*)exit 64;;esac
[ -f "$image" ] && [ ! -L "$image" ]
L=$(losetup --find --show --partscan "$image");r=$(mktemp -d)
trap 'mountpoint -q "$r" && umount "$r" || :;losetup -d "$L";rmdir "$r"' EXIT
mount ${L}p3 "$r"
python3 - "$r/grub/grub.cfg" <<'PY'
from pathlib import Path
import sys
p=Path(sys.argv[1]);s=p.read_text();assert s.count('\nlinux ')==1 and 'systemd.gpt_auto=' not in s;s=s.replace(' loglevel=4 panic=3',' systemd.gpt_auto=0 loglevel=4 panic=3');assert s.count('systemd.gpt_auto=0')==1;p.write_text(s)
PY
sync -f "$r";umount "$r";e2fsck -fn ${L}p3
printf 'M110_BIOS_EXPLICIT_MOUNTS_CONFIGURED\n'
