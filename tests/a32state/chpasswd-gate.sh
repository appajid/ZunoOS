#!/bin/sh
set -eu
/usr/lib/zunoos/state-real-chpasswd "$@"
test "${1-}" = -P
test -d "$2/identity"
test ! -e "$2/installation-complete"
grep -F " $2 " /proc/self/mountinfo > /dev/null
echo STATE_ACTIVE_WRITE_GATE > /dev/console
# No sync, unmount or successful return to the installer at this gate.
while :;do sleep 1;done
