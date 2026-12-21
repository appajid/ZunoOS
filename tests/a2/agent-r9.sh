#!/bin/sh
set -eu
port=/dev/virtio-ports/org.zunoos.test
for n in $(seq 1 200);do [ ! -e "$port" ] || break;sleep .1;done
exec 3<>"$port"
echo A2_AGENT_READY
while IFS= read -r cmd <&3;do
 case "$cmd" in
 A2_TEST)
  mkdir -p /run/zuno-a2/pam
  cp -a /etc/pam.d/. /run/zuno-a2/pam/
  mount --bind /run/zuno-a2/pam /etc/pam.d
  before=$(sha256sum /etc/shadow)
  cp /etc/shadow /run/zuno-a2/shadow;chmod 600 /run/zuno-a2/shadow
  mount --bind /run/zuno-a2/shadow /etc/shadow
  set +e
  echo A2_TARGET_ARCH=$(uname -m) KERNEL=$(uname -r) PAGE_SIZE=$(getconf PAGESIZE)
  dpkg-query -W libpam0g libpam-modules
  /state/qa-tools/lifetime-test
  unit=$?
  /state/qa-tools/session-tests /state/qa-tools/owner-before /state/qa-tools/pam-test.so
  before_result=$?
  echo A2_BEFORE_RESULT=$before_result
  for n in $(seq 1 100);do
   live=0
   for f in /proc/[0-9]*/comm;do IFS= read -r name < "$f" 2>/dev/null || continue;[ "$name" != owner-before ] || live=1;done
   [ "$live" = 1 ] || break
   sleep .02
  done
  /state/qa-tools/session-tests /state/qa-tools/session-owner /state/qa-tools/pam-test.so
  real=$?
  set -e
  umount /etc/shadow
  test "$(sha256sum /etc/shadow)" = "$before"
  echo A2_SHADOW_ORIGINAL_UNCHANGED
  umount /etc/pam.d
  test ! -e /etc/pam.d/zuno-session
  echo A2_TEST_RESULT unit=$unit before=$before_result real=$real
  ;;
 SHUTDOWN) sync;systemctl poweroff;;
 *) echo A2_UNKNOWN_COMMAND;;
 esac
done
