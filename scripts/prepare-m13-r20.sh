#!/bin/bash
set -euo pipefail
a=$1;D=build/m13-r20-$a;S=build/m13-r20-stage-$a
L=$(losetup --find --show --partscan "$S/stage.img");p=$L;[ "$a" != amd64 ]||p=${L}p1
r=$(mktemp -d)
cleanup(){ for x in "$r/dev" "$r/proc" "$r/sys" "$r";do mountpoint -q "$x"&&umount "$x"||:;done;losetup -d "$L";rmdir "$r";};trap cleanup EXIT
mount "$p" "$r";mount --bind /dev "$r/dev";mount -t proc proc "$r/proc";mount --bind /sys "$r/sys"
install -m755 tests/m13/initramfs-bottom-memory-budget "$r/etc/initramfs-tools/scripts/init-bottom/01-zuno-m13"
install -D -m644 "build/m13-gpu-r2-$a/virtio-gpu.ko" "$r/lib/modules/7.3.4-zuno-m12/updates/zuno-m13/virtio-gpu.ko"
for f in cp chmod rmdir;do test -x "$r/usr/bin/$f";done
test -f "$r/etc/systemd/system/zuno-resume.service"
test -f "$r/etc/systemd/journald.conf.d/m9.conf"
test -x "$r/usr/bin/du"
if [ "$a" = amd64 ];then
 install -D -m644 build/m13-lpc-r3-amd64/lpc_ich.ko "$r/lib/modules/7.3.4-zuno-m12/updates/zuno-m13/lpc_ich.ko"
 printf '\nlpc_ich\n' >> "$r/etc/initramfs-tools/modules"
fi
chroot "$r" depmod -a 7.3.4-zuno-m12
printf '\nvirtio_gpu\n' >> "$r/etc/initramfs-tools/modules"
chroot "$r" update-initramfs -u -k 7.3.4-zuno-m12
cp "$r/boot/initrd.img-7.3.4-zuno-m12" "$D/m13-initrd.img"
sync -f "$r";cleanup;trap - EXIT
I=/var/tmp/m13-r20-ir-$a;[ ! -e "$I" ];unmkinitramfs "$D/m13-initrd.img" "$I"
python3 - "$I" "$a" <<'PY'
from pathlib import Path
import sys,json
p=next(Path(sys.argv[1]).rglob('scripts/init-bottom/ORDER'));s=p.read_text();assert s.index('/00-zuno-m12 ')<s.index('/01-zuno-m13 ')<s.index('/udev ')
Path(f'evidence/m13-r20/{sys.argv[2]}-initrd-order.json').write_text(json.dumps({'result':'verified','order':s},indent=2)+'\n')
PY
cmp "$(find "$I" -path '*/updates/zuno-m13/virtio-gpu.ko' -type f)" "build/m13-gpu-r2-$a/virtio-gpu.ko"
if [ "$a" = amd64 ];then cmp "$(find "$I" -path '*/updates/zuno-m13/lpc_ich.ko' -type f)" build/m13-lpc-r3-amd64/lpc_ich.ko;fi
L=$(losetup --find --show --partscan "$D/reliability.img");r=$(mktemp -d)
trap 'mountpoint -q "$r"&&umount "$r"||:;losetup -d "$L";rmdir "$r"' EXIT
mount "${L}p3" "$r"
cp "$D/m13-initrd.img" "$r/m13-initrd.img"
sed -i 's@initrd ($sysroot)/boot/zuno-initrd@initrd ($bootstate)/m13-initrd.img@;s/zuno.m12=1/zuno.m12=1 zuno.m13=verify/' "$r/grub/grub.cfg"
cp "$r/grub/grub.cfg" "$D/grub.cfg"
sync -f "$r";umount "$r";e2fsck -fn "${L}p3";losetup -d "$L";rmdir "$r";trap - EXIT
cmp tests/m13/agent-memory-budget.sh "$D/tools/agent.sh";chmod 555 "$D/tools/agent.sh" "$D/tools/m13-probe"
sha256sum "$D/tools/"* "$D/m13-initrd.img" > "$D/fixture-SHA256SUMS"
echo M13_PREPARED "$a"
