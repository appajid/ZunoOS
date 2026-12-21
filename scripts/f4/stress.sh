#!/bin/bash
set -euo pipefail
cd /run/fex
d=/sys/fs/cgroup/system.slice/zuno-fex-gui.service
mkdir pages
mount -t tmpfs -o size=256M,noswap tmpfs pages
dd if=/dev/urandom of=pages/held bs=1M count=224 status=none
stat -c %s pages/held > held
(
    while test ! -e stop; do
        dd if=/dev/vda5 of=/dev/null bs=1M count=320 status=none
        echo read >> reads
        sleep 3
    done
) &
reader=$!
while test ! -e stop; do
    if test -e auto && test ! -e reserve.active; then bash media/reserve.sh consider; fi
    gui=0; editor=0
    cli=0
    for p in $(cat "$d/cgroup.procs"); do
        read -r name <"/proc/$p/comm" 2>/dev/null || continue
        case "$name" in notepad++.exe) editor=1;; 7zFM.exe) gui=1;; 7z.exe) cli=1;; esac
    done
    devices=(/sys/block/zram0/mm_stat)
    if test -f reserve.active; then devices+=(/sys/block/zram1/mm_stat); fi
    awk -v editor="$editor" -v gui="$gui" -v cli="$cli" '/^MemAvailable:/ {a=$2}
      /^pgscan_(kswapd|direct) / {s+=$2} /^oom_kill / {o=$2}
      /^SwapFree:/ {f=$2}
      FILENAME ~ /mm_stat$/ {z+=$3}
      FILENAME=="/proc/uptime" {printf "F4_SAMPLE %.2f %d %d %d %d %d %d %d %d\n",$1,a,s,o,f,z,gui,cli,editor}' /proc/meminfo /proc/vmstat "${devices[@]}" /proc/uptime >>samples
    sleep 1
done
wait "$reader"
umount pages
touch finished
