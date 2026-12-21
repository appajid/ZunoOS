#!/bin/sh
# Test fixture only. Fixed cases from a root-owned data file; no command shell interface.
set -eu
casefile=/state/m9-test-case
phasefile=/state/m9-test-phase
case=$(cat "$casefile")
phase=$(cat "$phasefile" 2>/dev/null || true)
version=$(cat /usr/lib/zunoos/system-version)
slot=$(sed -n 's/.*rauc.slot=\([AB]\).*/\1/p' /proc/cmdline)
note(){ printf 'ZUNO_M9_TEST %s\n' "$*"; }
phase(){ printf '%s\n' "$1" > "$phasefile";sync; }
check_data(){ [ "$(cat /state/user/persistence-token)" = ZUNO_M9_PERSISTENT_DATA_V1 ];[ "$(cat /state/schema)" = 1 ];[ "$(cat /var/lib/zuno-user/update-persistence.txt)" = 'This native user file must survive updates and fallback.' ]; }
finish(){ check_data;note "PASS case=$case phase=$phase slot=$slot version=$version data=preserved";sync;note M10_AB_DESKTOP_READY;exec sleep infinity; }
check_data
note "BEGIN case=$case phase=$phase slot=$slot version=$version"
case "$case" in
 baseline)
  sleep 60
  for n in 1 2 3;do note "IDLE_SAMPLE=$n";cat /proc/meminfo /proc/stat;[ "$n" = 3 ] || sleep 5;done
  if systemctl is-active --quiet rauc.service;then note FAIL_UPDATER_RESIDENT;exit 1;fi
  note UPDATER_IDLE_NO_DAEMON
  finish;;
 bad-signature|wrong-arch)
  if /usr/lib/zunoos/zuno-update stage "$case.raucb";then note FAIL_UNTRUSTED_UPDATE_ACCEPTED;exit 1;fi
  [ "$slot:$version" = A:v1 ];finish;;
 valid)
  if [ "$phase" = pending ];then [ "$slot:$version" = B:v2 ];finish;fi
  [ "$slot:$version" = A:v1 ];phase pending
  /usr/lib/zunoos/zuno-update stage v2.raucb
  systemctl reboot;;
 failed-boot)
  if [ "$phase" = pending ];then [ "$slot:$version" = A:v1 ];finish;fi
  [ "$slot:$version" = A:v1 ];phase pending
  /usr/lib/zunoos/zuno-update stage badboot.raucb
  systemctl reboot;;
 interrupted)
  if [ "$phase" = pending ];then [ "$slot:$version" = A:v1 ];finish;fi
  [ "$slot:$version" = A:v1 ];phase pending
  /usr/lib/zunoos/zuno-update stage v2.raucb
  note FAIL_CUT_WAS_NOT_TRIGGERED;exit 1;;
 *) note FAIL_UNKNOWN_CASE;exit 64;;
esac
