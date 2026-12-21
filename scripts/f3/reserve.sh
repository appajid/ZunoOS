#!/bin/bash
# Root-side lifecycle hook in an isolated QA VM, never called by Wine.
# State belongs to the root-owned session directory, outside the app share.
set -euo pipefail
cd /run/fex
test "$(id -u)" = 0
test "$(uname -m)" = aarch64
test "$(cat /sys/block/zram0/disksize)" = 536870912
dev=/dev/zram1
sys=/sys/block/zram1
case "$1" in
  consider)
    test ! -e reserve.active || exit 0
    free=$(awk '/^SwapFree:/ {print $2}' /proc/meminfo)
    if (( free >= 196608 )); then
        echo F3_RESERVE_DEFER "$free"
        exit 0
    fi
    test ! -e "$sys"
    test "$(cat /sys/class/zram-control/hot_add)" = 1
    cleanup() {
        if grep -q "^$dev " /proc/swaps; then swapoff "$dev"; fi
        echo 1 >"$sys/reset"
        echo 1 >/sys/class/zram-control/hot_remove
    }
    trap cleanup EXIT
    for n in {1..50}; do test ! -b "$dev" || break; sleep .1; done
    test -b "$dev"
    echo zstd >"$sys/comp_algorithm"
    echo 256M >"$sys/disksize"
    echo 64M >"$sys/mem_limit"
    mkswap "$dev"
    swapon -p 90 "$dev"
    grep -F '[zstd]' "$sys/comp_algorithm"
    grep "^$dev " /proc/swaps
    touch reserve.active
    trap - EXIT
    echo F3_RESERVE_ON "$free" "$(cat "$sys/disksize")" "$(awk '{print $4}' "$sys/mm_stat")"
    ;;
  release)
    if test -f reserve.active; then
        # Only attempt a drain with room to page in the entire extra device.
        test "$(awk '/^MemAvailable:/ {print $2}' /proc/meminfo)" -gt 327680
        echo F3_RESERVE_PEAK "$(awk '{print $5}' "$sys/mm_stat")"
        swapoff "$dev"
        echo 1 >"$sys/reset"
        echo 1 >/sys/class/zram-control/hot_remove
        test ! -e "$sys"
        mv reserve.active reserve.released
        echo F3_RESERVE_OFF
    fi
    grep '^SwapTotal:' /proc/meminfo
    ;;
  *) exit 64 ;;
esac
