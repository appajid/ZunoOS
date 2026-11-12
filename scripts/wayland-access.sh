#!/bin/sh
set -eu
n=0
while [ ! -S /run/zuno/wayland-0 ]; do
 n=$((n+1)); [ "$n" -lt 200 ] || exit 1; sleep .05
done
chgrp zuno-app /run/zuno/wayland-0
chmod 660 /run/zuno/wayland-0
