#!/bin/bash
# Inputs are four separate temporary QCOW2 children, never the signed parent.
set -euo pipefail
export LC_ALL=C
trap 'echo FAILED_LINE_$LINENO' ERR
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mountpoint -q /dev || mount -t devtmpfs dev /dev
mkdir /run/scenarios
mount -t tmpfs -o size=800m tmpfs /run/scenarios
cd /run/scenarios
mkdir boot
for item in b:damaged c:wrong d:missing e:short; do
    label=${item#*:}
    disk=vd${item%:*}
    test "$(cat /sys/block/$disk/serial)" = r3-$label
    test "$(blkid -s LABEL -o value /dev/${disk}3)" = ZUNOBOOT
    mount -t ext2 /dev/${disk}3 boot
    test "$(grub-editenv boot/grub/grubenv list | grep ORDER=)" = "ORDER=B A"
    echo '@KERNEL@  boot/zuno-guard-kernel' | sha256sum -c -
    echo '@INIT@  boot/zuno-guard-initrd' | sha256sum -c -
    case "$label" in
      damaged)
        # Alter a single byte within the signed payload, away from its superblock.
        python3 - <<'FAULT'
with open('/dev/vdb5','r+b',buffering=0) as f:
    f.seek(1048576)
    original=f.read(1)
    assert len(original)==1
    changed=bytes([original[0]^1])
    f.seek(1048576)
    assert f.write(changed)==1
    f.seek(1048576)
    assert f.read(1)==changed
    print('DAMAGED_OFFSET 1048576',original.hex(),changed.hex())
FAULT
        ;;
      wrong)
        grep -Fq 'rauc.slot=$chosen' boot/grub/grub.cfg
        sed -i 's/rauc.slot=$chosen/rauc.slot=A/' boot/grub/grub.cfg
        grep -Fq 'rauc.slot=A' boot/grub/grub.cfg
        ;;
      missing|short)
        unmkinitramfs boot/zuno-guard-initrd "$label"
        echo "@SCRIPT_SHA@  $label/scripts/zuno-root-verify" | sha256sum -c -
        if [ "$label" = missing ];then
            mv missing/scripts/zuno-hash /run/scenarios/withheld
        else
            mv short/scripts/zuno-read short/scripts/zuno-prefix
            printf '%s\n' '#!/bin/sh' '/scripts/zuno-prefix -c 4096 "$3" || exit 9' \
                'echo GUARD_TEST_SHORT_READ_4096 >/dev/console' 'exit 7' > short/scripts/zuno-read
            chmod 755 short/scripts/zuno-read
        fi
        (cd "$label"; find . -print0 | sort -z | cpio --quiet --reproducible -o -0 -H newc | gzip -n -6) > boot/zuno-guard-initrd
        sha256sum boot/zuno-guard-initrd
        ;;
    esac
    sync
    umount boot
    echo GUARD_FAULT_READY_$label
done
