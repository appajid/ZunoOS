#!/bin/sh
set -eu
n=0
while :;do
 for p in /sys/class/drm/card[0-9]*;do
  [ -e "$p/device" ] && [ -e "/dev/dri/${p##*/}" ] && exit 0
 done
 n=$((n+1));[ "$n" -lt 120 ] || { echo M8_DRM_DEVICE_TIMEOUT;exit 1; };sleep .25
done
