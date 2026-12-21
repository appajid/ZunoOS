#!/bin/sh
# QA-only wrappers in disposable installer roots; never part of packaged tools.
set -eu
name=${0##*/};real=/usr/lib/zunoos/a32-real-$name
a=$(cat /etc/a32-arch);d="/Volumes/Macintosh HD2/ZunoOS/build/a32-r2-$a"
checkpoint(){
 touch "$d/checkpoint-$1.ready"
 echo "A32_CHECKPOINT=$1" > /dev/console
 while [ ! -e "$d/continue-$1" ];do sleep .1;done
}
if [ -e /run/a32-cut-armed ];then
 if [ "$name" = cryptsetup ] && [ "$1" = luksFormat ];then checkpoint before-format;fi
 if [ "$name" = cryptsetup ] && [ "$1" = luksAddKey ];then checkpoint before-recovery-key;touch /run/a32-mid-seen;fi
 if [ "$name" = losetup ] && [ "$1" = -d ] && [ -e /run/a32-mid-seen ];then
  "$real" "$@"
  checkpoint before-publication
  exit 0
 fi
fi
exec "$real" "$@"
