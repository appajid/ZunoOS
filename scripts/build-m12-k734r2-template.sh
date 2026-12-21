#!/bin/sh
set -eu
[ "$(uname -s)" = Linux ] && [ "$(id -u)" = 0 ] || exit 64
arch=$1;case "$arch" in amd64|arm64);;*)exit 64;;esac
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd);out="$repo/build/m12-k734r2-$arch";disk="$out/install-template.img"
[ ! -e "$disk" ];[ -s "$out/root-v1.squashfs" ]
[ "$(stat -c %s "$out/root-v1.squashfs")" -lt 1073741824 ]
truncate -s 2756M "$disk"
parted -s "$disk" mklabel gpt
parted -s "$disk" mkpart BIOSBOOT 1MiB 2MiB
parted -s "$disk" set 1 bios_grub on
parted -s "$disk" mkpart ZUNOEFI fat32 2MiB 130MiB
parted -s "$disk" set 2 esp on
parted -s "$disk" mkpart ZUNOBOOT ext2 130MiB 194MiB
parted -s "$disk" mkpart ZUNO_ROOT_A 194MiB 1218MiB
parted -s "$disk" mkpart ZUNO_ROOT_B 1218MiB 2242MiB
parted -s "$disk" mkpart ZUNOSTATE ext4 2242MiB 2754MiB
L=$(losetup --find --show --partscan "$disk")
R=$(losetup --find --show --partscan "$repo/build/m12-k734r2-stage-$arch/stage.img");rpart=$R
[ "$arch" != amd64 ] || rpart=${R}p1
root=$(mktemp -d);state=$(mktemp -d)
cleanup(){ for p in "$root/efi" "$root/boot-state" "$state" "$root/dev" "$root/proc" "$root/sys" "$root";do mountpoint -q "$p" && umount "$p" || :;done;losetup -d "$L" "$R" || :;rmdir "$root" "$state" || :;};trap cleanup EXIT
mkfs.vfat -F32 -n ZUNOEFI ${L}p2
mkfs.ext2 -F -L ZUNOBOOT ${L}p3
mkfs.ext4 -F -L ZUNOSTATE ${L}p6
# Sparse regular-file initialization avoids allocating empty slot tails.
python3 - "$disk" "$out/root-v1.squashfs" <<'PY'
import sys
with open(sys.argv[1],'r+b',buffering=0) as target:
 for mib in [194]:
  target.seek(mib*1024*1024)
  with open(sys.argv[2],'rb') as source:
   while b:=source.read(4194304):target.write(b)
PY
mount ${L}p6 "$state"
mkdir -p "$state/seed" "$state/rauc" "$state/user" "$state/inbox"
chmod 700 "$state/rauc" "$state/user"
tar -C "$state/seed" -xf "$repo/build/m12-k734r2-stage-$arch/initial-state.tar"
for name in zuno-user zuno-app zuno-documents systemd;do mv "$state/seed/var/lib/$name" "$state/$name";done
mv "$state/seed/opt/zuno" "$state/apps";rm -rf "$state/seed"
printf 'ZUNO_M9_PERSISTENT_DATA_V1\n' > "$state/user/persistence-token"
printf '1\n' > "$state/schema"
printf 'baseline\n' > "$state/m9-test-case"
printf 'This native user file must survive updates and fallback.\n' > "$state/zuno-user/update-persistence.txt";chown 996:996 "$state/zuno-user/update-persistence.txt";chmod 600 "$state/zuno-user/update-persistence.txt"
cp "$repo/build/m12-k734r2-stage-$arch/initial-shadow" "$state/initial-shadow"
cp "$repo/build/m12-k734r2-stage-$arch/initial-passwd" "$state/initial-passwd"
printf 'M12 encrypted persistence café\n' > "$state/zuno-user/m12-private.txt";chown 996:996 "$state/zuno-user/m12-private.txt";chmod 600 "$state/zuno-user/m12-private.txt"
# Effective session Group=zuno-app is selected by the app.conf drop-in.
unsquashfs -cat "$out/root-v1.squashfs" etc/group > "$out/seed-groups.txt"
gid=$(awk -F: '$1=="zuno-app"{print $3}' "$out/seed-groups.txt")
[ -n "$gid" ];chgrp -R "$gid" "$state/zuno-user"
umount "$state"
mount "$rpart" "$root";mount ${L}p3 "$root/boot-state";mount ${L}p2 "$root/efi"
mount --bind /dev "$root/dev";mount -t proc proc "$root/proc";mount --bind /sys "$root/sys"
if [ "$arch" = amd64 ];then
 chroot "$root" grub-install --target=i386-pc --boot-directory=/boot-state --recheck "$L"
 console=ttyS0
else
 chroot "$root" grub-install --target=arm64-efi --efi-directory=/efi --boot-directory=/boot-state --removable --no-nvram --recheck
 console=ttyAMA0
fi
sed "s/@CONSOLE@/$console/" "$repo/config/updates/grub.cfg" > "$root/boot-state/grub/grub.cfg"
if [ "$arch" = arm64 ];then sed -i '/^serial /d;s/terminal_input console serial/terminal_input console/;s/terminal_output console serial/terminal_output console/' "$root/boot-state/grub/grub.cfg";fi
chroot "$root" grub-editenv /boot-state/grub/grubenv create
chroot "$root" grub-editenv /boot-state/grub/grubenv set 'ORDER=A B' A_OK=1 A_TRY=0 B_OK=0 B_TRY=0 STATE_SCHEMA=1
sed -i 's/zuno.m9=1/zuno.m9=1 zuno.m12=1 systemd.gpt_auto=0/' "$root/boot-state/grub/grub.cfg"
cp "$root/boot-state/grub/grub.cfg" "$out/grub.cfg"
chroot "$root" grub-editenv /boot-state/grub/grubenv list > "$out/initial-grubenv.txt"
systemd-analyze --root="$root" verify zuno-update-health.service
sync
cleanup;trap - EXIT
parted -s "$disk" unit B print > "$out/partition-layout.txt"
python3 - "$disk" "$arch" <<'PYCODE'
import sys
with open(sys.argv[1],'r+b') as f:f.seek(524288);f.write(('ZUNO_INSTALL_M12 arch='+sys.argv[2]+'\n').encode().ljust(64,b'\0'))
PYCODE
sha256sum "$disk" > "$out/base-image.sha256"
printf 'M9_AB_DISK_BUILT arch=%s\n' "$arch"
