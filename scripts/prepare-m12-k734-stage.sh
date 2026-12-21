#!/bin/bash
set -euo pipefail
arch=$1;out=build/m12-k734-stage-$arch
image=$out/stage.img;[ -f "$image" ] && [ ! -L "$image" ]
L=$(losetup --find --show --partscan "$image");p=$L;[ "$arch" != amd64 ]||p=${L}p1
r=$(mktemp -d)
cleanup(){ for x in "$r/dev/pts" "$r/dev" "$r/proc" "$r/sys" "$r";do mountpoint -q "$x"&&umount "$x"||:;done;losetup -d "$L";rmdir "$r";};trap cleanup EXIT
mount "$p" "$r"
mount --bind /dev "$r/dev";mount --bind /dev/pts "$r/dev/pts";mount -t proc proc "$r/proc";mount --bind /sys "$r/sys"
# Kernel scripts will not regenerate a live host GRUB configuration. Factory GRUB
# is generated independently after payload signing; hooks are restored afterwards.
for dir in postinst.d postrm.d;do
 f="$r/etc/kernel/$dir/zz-update-grub";[ ! -e "$f" ]||mv "$f" "$f.m12-saved"
done
mapfile -t old < <(chroot "$r" dpkg-query -W '-f=${binary:Package} ${db:Status-Status}\n' 'linux-image-*' | awk '$2=="installed"{print $1}')
if [ "${#old[@]}" -gt 0 ];then chroot "$r" env DEBIAN_FRONTEND=noninteractive dpkg --remove "${old[@]}";fi
# Source root's previous initramfs/kernel hardlinks are intentionally replaced.
rm -f "$r/boot/zuno-vmlinuz" "$r/boot/zuno-initrd"
rm -f "$r/etc/initramfs-tools/scripts/init-bottom/zuno-m12"
install -m755 config/installer/initramfs-bottom "$r/etc/initramfs-tools/scripts/init-bottom/00-zuno-m12"
install -m755 config/installer/initramfs-hook "$r/etc/initramfs-tools/hooks/zuno-m12"
printf 'virtio_pci\nvirtio_blk\nvirtio_console\nsquashfs\next4\ndm_crypt\nxts\n9pnet_virtio\n9p\n' > "$r/etc/initramfs-tools/modules"
ver=7.3.4-zuno-m12
install -m644 "build/kernel-7.3.4-$arch/zuno-kernel-qemu_7.3.4-1_$arch.deb" "$r/tmp/zuno-kernel.deb"
chroot "$r" dpkg --install /tmp/zuno-kernel.deb
rm "$r/tmp/zuno-kernel.deb"
chroot "$r" depmod -a "$ver"
chroot "$r" update-initramfs -c -k "$ver"
ln "$r/boot/vmlinuz-$ver" "$r/boot/zuno-vmlinuz"
ln "$r/boot/initrd.img-$ver" "$r/boot/zuno-initrd"
# A template must contain no inherited, unlocked user credential.
: > "$r/etc/machine-id"
sed -i 's/^root:[^:]*/root:!/;s/^zuno:[^:]*/zuno:!/' "$r/etc/shadow"
for dir in postinst.d postrm.d;do
 f="$r/etc/kernel/$dir/zz-update-grub";[ ! -e "$f.m12-saved" ]||mv "$f.m12-saved" "$f"
done
chroot "$r" dpkg --audit
chroot "$r" dpkg-query -W '-f=${binary:Package}\t${Version}\t${Architecture}\t${Installed-Size}\t${db:Status-Status}\n' > "$out/packages-all.tsv"
# Read back generated script ordering before any guest is booted.
i=/var/tmp/m12-k734-inspect-$arch;[ ! -e "$i" ];unmkinitramfs "$r/boot/zuno-initrd" "$i"
python3 - "$i" "$arch" <<'PY'
from pathlib import Path
import sys,json
r=Path(sys.argv[1]);a=sys.argv[2];p=next(r.rglob('scripts/init-bottom/ORDER'));s=p.read_text();assert s.index('/00-zuno-m12 ')<s.index('/udev ');assert '/zuno-m12 ' not in s
assert list(r.rglob('95-dm-notify.rules'))
Path(f'evidence/m12-k734/{a}-initrd-order-audit.json').write_text(json.dumps({'result':'verified','unlock_before_udev_cleanup':True,'dm_notify_rules_present':True,'order':s},indent=2)+'\n')
PY
cp "$r/boot/zuno-vmlinuz" "$out/vmlinuz";cp "$r/boot/zuno-initrd" "$out/initrd.img"
sync -f "$r";cleanup;trap - EXIT
echo M12_K734_STAGE_PREPARED "$arch"
