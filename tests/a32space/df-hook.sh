#!/bin/sh
set -eu
out=$(/usr/lib/zunoos/space-real-df "$@")
if [ -f /run/space-race-armed ];then
 rm /run/space-race-armed
 avail=$(printf '%s\n' "$out"|tail -n1|tr -d ' ')
 test "$avail" -gt 3000000000
 fallocate -l "$((avail-32*1024*1024))" /space/race-filler
 echo SPACE_RACE_SPACE_CONSUMED > /dev/console
fi
printf '%s\n' "$out"
