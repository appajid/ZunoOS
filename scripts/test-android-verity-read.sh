#!/bin/bash
# Run only inside the disposable engineering guest, after the timed launch.
set -euo pipefail
export LC_ALL=C
w=$(mktemp -d /run/zuno-verity-qa.XXXXXX)
name=zuno-verity-qa-$$
device=
cleanup() {
    if [ -b "/dev/mapper/$name" ]; then veritysetup close "$name"; fi
    if [ -n "$device" ]; then losetup -d "$device"; fi
    rm -rf "$w"
}
trap cleanup EXIT
head -c 1048576 /dev/urandom > "$w/data"
touch "$w/tree"
salt=ec40d1dcc70f6d8285255f95dcaecd6024329cf986be05fa54561da5f20cf2dc
flags=(--no-superblock --format=1 --hash=sha256 --salt="$salt" --data-block-size=4096 --hash-block-size=4096)
digest=$(veritysetup format "${flags[@]}" "$w/data" "$w/tree" | awk '/^Root hash:/ {print $NF}')
cat "$w/data" "$w/tree" > "$w/both"
# Prove unmodified bytes are readable, then re-open after changing just one data block.
for mode in good damaged; do
    if [ "$mode" = damaged ]; then
        dd if=/dev/zero of="$w/both" bs=4096 seek=128 count=1 conv=notrunc status=none
    fi
    device=$(losetup --find --show -r "$w/both")
    veritysetup open "${flags[@]}" --data-blocks=256 --hash-offset=1048576 "$device" "$name" "$device" "$digest"
    if [ "$mode" = good ]; then
        cmp -n 1048576 "$w/data" "/dev/mapper/$name"
    else
        if dd if="/dev/mapper/$name" of=/dev/null bs=4096 skip=128 count=1 status=none; then exit 1; fi
        dmsetup status "$name" | grep -E 'verity C'
    fi
    veritysetup close "$name"
    losetup -d "$device"
    device=
done
echo ZUNO_GUEST_VERITY_REFUSED_DAMAGED_BLOCK
