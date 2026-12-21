#!/bin/sh
set -eu
out=build/m11-probe-arm64;image=$(readlink -f "$out/rootfs.ext4")
L=$(losetup --find --show "$image");r=$(mktemp -d)
cleanup(){ for d in "$r/dev/pts" "$r/dev" "$r/proc" "$r/sys" "$r";do mountpoint -q "$d" && umount "$d" || :;done;losetup -d "$L";rmdir "$r";};trap cleanup EXIT
# Temporary compiler-only tuning previously diagnosed for 9p-backed loop images.
python3 - "$L" <<'PY'
import sys,json
from pathlib import Path
q=Path('/sys/block')/Path(sys.argv[1]).name/'queue/wbt_lat_usec';old=q.read_text().strip();assert old in ['2000','0']
if old=='2000':Path('evidence/m11/compiler-loop-tuning.json').write_text(json.dumps({'scope':'compiler VM only, never target OS or physical cache/flush settings','queue':str(q),'before':old},indent=2)+'\n');q.write_text('0')
PY
mount "$L" "$r";mount --bind /dev "$r/dev";mount --bind /dev/pts "$r/dev/pts";mount -t proc proc "$r/proc";mount --bind /sys "$r/sys"
chroot "$r" dpkg-query -W '-f=${binary:Package}\t${Version}\t${Architecture}\t${Installed-Size}\n' > "$out/wine-packages-before.tsv"
readlink "$r/etc/resolv.conf" > "$out/resolv.conf-target.txt"
rm "$r/etc/resolv.conf";cp -L /etc/resolv.conf "$r/etc/resolv.conf"
chroot "$r" apt-get update
chroot "$r" apt-get install -y --no-install-recommends --no-upgrade wine64 fonts-wine
chroot "$r" apt-get clean
chroot "$r" dpkg --audit
chroot "$r" dpkg-query -W '-f=${binary:Package}\t${Version}\t${Architecture}\t${Installed-Size}\n' > "$out/wine-packages-after.tsv"
rm "$r/etc/resolv.conf";ln -s "$(cat "$out/resolv.conf-target.txt")" "$r/etc/resolv.conf"
find "$r/var/lib/apt/lists" -mindepth 1 -maxdepth 1 -exec rm -rf -- {} +
chroot "$r" /sbin/ldconfig -X
chroot "$r" /usr/lib/systemd/systemd-update-done
cleanup;trap - EXIT
printf 'M11_ARM_WINE_PREPARED\n'
