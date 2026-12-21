#!/bin/bash
set -euo pipefail
a=$1;out=build/m12-k734r2-stage-$a
until [ -f "$out/stage-clone.ready" ] && [ -f "build/m12-rauc-$a/package.sha256" ];do sleep 2;done
sha256sum -c "build/m12-rauc-$a/package.sha256"
L=$(losetup --find --show --partscan "$out/stage.img");p=$L;[ "$a" != amd64 ]||p=${L}p1
r=$(mktemp -d)
cleanup(){ for x in "$r/dev/pts" "$r/dev" "$r/proc" "$r/sys" "$r";do mountpoint -q "$x"&&umount "$x"||:;done;losetup -d "$L";rmdir "$r";};trap cleanup EXIT
mount "$p" "$r"
mount --bind /dev "$r/dev";mount --bind /dev/pts "$r/dev/pts";mount -t proc proc "$r/proc";mount --bind /sys "$r/sys"
install -m644 "build/m12-rauc-$a/rauc_1.13-3+deb13u1+zuno1_$a.deb" "$r/tmp/rauc-m12.deb"
chroot "$r" dpkg --install /tmp/rauc-m12.deb
rm "$r/tmp/rauc-m12.deb"
chroot "$r" dpkg --audit
chroot "$r" dpkg-query -W '-f=${binary:Package}\t${Version}\t${Architecture}\t${Installed-Size}\t${db:Status-Status}\n' > "$out/packages-all.tsv"
cmp "$r/boot/zuno-vmlinuz" "build/kernel-7.3.4-$a/vmlinuz"
cp "$r/boot/zuno-vmlinuz" "$out/vmlinuz";cp "$r/boot/zuno-initrd" "$out/initrd.img"
cmp "$out/initrd.img" "build/m12-k734-stage-$a/initrd.img"
cp "evidence/m12-k734/$a-initrd-order-audit.json" "evidence/m12-k734r2/$a-initrd-order-audit.json"
sync -f "$r";cleanup;trap - EXIT
echo M12_K734R2_STAGE_RAUC_FIXED "$a"
