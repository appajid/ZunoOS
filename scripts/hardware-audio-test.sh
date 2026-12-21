#!/bin/sh
# Bounded analog test: explicit dB target, saved mixer evidence, no raw-percent guess.
set -u
[ "$(uname -s)" = Linux ] && [ "$(id -u)" = 0 ] && [ "$(cat /etc/zunoos-m8-diagnostic 2>/dev/null)" = experimental-test-media-only ] || exit 64
[ "$#" = 3 ] || exit 2
card=$1;device=$2;level=$3
case "$card:$device:$level" in [0-7]:[0-7]:-30|[0-7]:[0-7]:-20) ;; *) exit 2;; esac
printf 'AUDIO_TEST_BEGIN card=%s device=%s target_db=%s\n' "$card" "$device" "$level"
printf '\nMIXER_BEFORE\n';amixer -c "$card" contents
# Mute the master while preparing slave routes, then unmute at the bounded target.
if ! amixer -c "$card" -- sset Master playback mute;then echo AUDIO_MASTER_UNAVAILABLE;exit 1;fi
for control in Speaker PCM;do
 if amixer -c "$card" sget "$control" >/dev/null 2>&1;then
  printf 'AUDIO_ROUTE control=%s\n' "$control"
  amixer -c "$card" -- sset "$control" playback 0dB unmute || printf 'AUDIO_ROUTE_LEVEL_UNSUPPORTED control=%s\n' "$control"
 fi
done
if ! amixer -c "$card" -- sset Master playback "${level}dB" unmute;then echo AUDIO_DB_LEVEL_FAILED;exit 1;fi
printf '\nMIXER_TEST_LEVEL\n';amixer -c "$card" contents
if timeout 15 speaker-test -D "plughw:$card,$device" -c2 -t sine -f440 -l1;then
 echo 'AUDIO_COMMAND_COMPLETED; physical audibility requires observation'
else rc=$?;printf 'AUDIO_COMMAND_FAILED status=%s\n' "$rc";exit 1;fi
printf '\nMIXER_AFTER\n';amixer -c "$card" contents
printf 'AUDIO_TEST_END\n'
