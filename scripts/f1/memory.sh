#!/bin/bash
# QA guests only. No host swap, disk swap or persistent sysctls.
set -euo pipefail
cd /run/fex
case "$1" in
  setup)
    test "$(uname -r)" = 7.3.4-zuno-m12
    test "$(uname -m)" = aarch64
    test "$(wc -l </proc/swaps)" = 1
    test ! -e /sys/block/zram0
    case "$2" in
      off) ;;
      zstd|lzo-rle)
        echo '05b8af1716133f7b9115a4a8a386caa752510faa01079e624bc983cb51dc99a0  media/zram.ko' | sha256sum -c -
        insmod media/zram.ko num_devices=1
        for n in {1..50}; do test -b /dev/zram0 && break; sleep .1; done
        test -b /dev/zram0
        echo "$2" >/sys/block/zram0/comp_algorithm
        echo 512M >/sys/block/zram0/disksize
        mkswap /dev/zram0
        swapon -p 100 /dev/zram0
        echo 100 >/proc/sys/vm/swappiness
        cat /sys/block/zram0/comp_algorithm
        grep -F "[$2]" /sys/block/zram0/comp_algorithm
        grep /dev/zram0 /proc/swaps ;;
      *) exit 64 ;;
    esac
    cat /proc/swaps
    echo SWAPPINESS=$(cat /proc/sys/vm/swappiness)
    echo BOOT_ID=$(cat /proc/sys/kernel/random/boot_id)
    ;;
  sample)
    d=/sys/fs/cgroup/system.slice/zuno-fex-gui.service
    systemctl is-active --quiet zuno-fex-gui
    for pid in $(cat "$d/cgroup.procs"); do
        echo PID=$pid $(cat /proc/$pid/comm) $(grep -E '^(Pss:|SwapPss:)' /proc/$pid/smaps_rollup)
    done
    for f in current peak swap.current high max; do echo "CG_$f=$(cat "$d/memory.$f")"; done
    cat "$d/memory.events"
    cat "$d/memory.pressure"
    ;;
  end) echo F1_COMPLETE ;;
  *) exit 64 ;;
esac
grep -E '^(MemAvailable|SwapFree|SwapTotal):' /proc/meminfo
awk '/^(pswpin|pswpout|oom_kill) / {print "vm_" $1 "=" $2}' /proc/vmstat
if test -e /sys/block/zram0/mm_stat; then echo ZRAM $(cat /sys/block/zram0/mm_stat); fi
