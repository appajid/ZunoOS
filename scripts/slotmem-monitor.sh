#!/bin/sh
set -eu
u=/usr/lib/zunoos/zuno-update
p=/sys/fs/cgroup/system.slice/zuno-update-install.service
stage=/state/rauc/local-candidate.raucb
sha256sum "$u"
grep -E 'MemTotal|MemAvailable' /proc/meminfo
sha256sum /dev/vda4 /dev/vda5 /boot-state/grub/grubenv >/run/initial
cat /run/initial
watch_memory() {
  i=0
  while [ ! -r "$p/memory.current" ] && [ "$i" -lt 300 ]; do sleep .1; i=$((i+1)); done
  [ -r "$p/memory.current" ] || return 1
  echo LIMITS "$(cat "$p/memory.high")" "$(cat "$p/memory.max")"
  while [ -r "$p/memory.current" ]; do
    bytes=$(stat -c %s "$stage" 2>/dev/null || echo 0)
    awk -v n="$bytes" 'FNR==1 && NF==1 {cur=$1} NF==2 {v[$1]=$2} END {print "MEM",n,cur,v["anon"],v["file"],v["file_dirty"],v["file_writeback"],v["kernel"],v["high"],v["max"],v["oom_kill"]}' "$p/memory.current" "$p/memory.stat" "$p/memory.events" || break
    sleep .2
  done
}
watch_memory >/run/measure 2>/dev/null &
watch=$!
rc=0
"$u" stage managed-alpha-update.raucb >/run/result 2>&1 || rc=$?
while [ "$rc" = 75 ]; do sleep 2; rc=0; "$u" stage-status >>/run/result 2>&1 || rc=$?; done
wait "$watch" || :
cat /run/measure
cat /run/result
echo STAGE_RESULT "$rc"
journalctl -b -u zuno-update-install.service --no-pager | grep -E 'peak|oom|Killed|memory|status=' || :
stat -c 'STAGED %s' "$stage" || :
if [ "$rc" != 0 ]; then
  sha256sum -c /run/initial
  "$u" stage-status && exit 1
  echo FAILURE_STATE_VERIFIED
fi
echo MONITOR_DONE
