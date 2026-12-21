#!/bin/sh
# Guest only. Read B, write only to a new encrypted scratch file.
set -eu
umask 077
cd /run/zuno-soak
test "$(findmnt -no SOURCE /state)" = /dev/mapper/zuno-state
test "$(blockdev --getsize64 /dev/vda5)" = 1073741824
set -- $(stat -f -c '%a %S' /state)
test $(($1*$2)) -gt 134217728
file=$(mktemp /state/.soak-XXXXXXXX)
mkdir pages
mount -t tmpfs -o size=2944M tmpfs pages
held=0
sample() {
    awk -v h="$held" '/^MemAvailable:/ {a=$2} /^pgscan_(kswapd|direct) / {s+=$2}
      /^oom_kill / {o=$2} $3=="vda" {r=$6;w=$10}
      FILENAME=="/proc/uptime" {printf "LOAD %.2f %d %d %d %d %d %d\n",$1,h,a,s,o,r,w}' \
      /proc/meminfo /proc/vmstat /proc/diskstats /proc/uptime >> samples
}
available() { awk '/^MemAvailable:/ {print int($2/1024)}' /proc/meminfo; }
grow() {
    dd if=/dev/zero of="pages/$held" bs=1M count=128 status=none
    held=$((held+128))
}
sample
while test "$held" -lt 2816 && test "$(available)" -gt 1024; do grow; done
test "$held" -ge 1536
(
    i=0
    while ! test -e stop; do
        dd if=/dev/vda5 of=/dev/null bs=1M count=64 skip=$((i%16*64)) status=none
        dd if=/dev/vda5 of=/dev/null bs=1M count=16 skip=$(((i+8)%16*64)) iflag=direct status=none
        dd if=/dev/urandom of=pattern bs=1M count=2 iflag=fullblock status=none
        dd if=pattern of="$file" bs=1M conv=fdatasync status=none
        dd if="$file" of=back bs=1M count=2 iflag=direct status=none
        test "$(stat -c %s back)" = 2097152
        cmp pattern back
        i=$((i+1))
        read -r now rest < /proc/uptime
        echo "PASS_IO $now $i" >> passes
        sleep 2
    done
) &
worker=$!
first=$(cut -d. -f1 /proc/uptime)
while ! test -e stop; do
    kill -0 "$worker"
    sample
    elapsed=$(($(cut -d. -f1 /proc/uptime)-first))
    if test "$elapsed" -ge 422 && test -s passes; then touch duration; fi
    if test "$elapsed" -gt 1450; then touch stop; exit 1; fi
    free=$(available)
    if test "$free" -lt 420 && test "$held" -ge 256; then
        held=$((held-128))
        unlink "pages/$held"
    elif test "$free" -gt 800 && test "$held" -lt 2816; then grow
    fi
    sleep 2
done
wait "$worker"
sample
unlink "$file"
umount pages
held=0
sample
touch complete
