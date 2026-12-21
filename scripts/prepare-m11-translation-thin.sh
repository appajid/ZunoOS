#!/bin/sh
set -eu
image=build/m11-translation-thin-arm64/rootfs.ext4
L=$(losetup --find --show "$image");r=$(mktemp -d)
trap 'mountpoint -q "$r" && umount "$r" || :;losetup -d "$L";rmdir "$r"' EXIT
mount "$L" "$r"
! chroot "$r" getent passwd 984
chroot "$r" useradd --system --uid 984 --user-group --no-create-home --shell /usr/sbin/nologin zuno-translation
mkdir -p "$r/usr/libexec"
install -m755 /usr/bin/qemu-x86_64 "$r/usr/libexec/zuno-m11-qemu-x86_64"
python3 - "$r" <<'PY'
from pathlib import Path
import sys
r=Path(sys.argv[1]);s=Path('/usr/lib/binfmt.d/qemu-x86_64.conf').read_text().strip();a=s.split(':');a[1]='zuno-m11-x64';a[-2]='/usr/libexec/zuno-m11-qemu-x86_64';a[-1]='OCF';(r/'etc/zunoos/m11-x64-binfmt.conf').write_text(':'.join(a)+'\n')
p=r/'usr/lib/zunoos/m11-test-agent';s=p.read_text();s=s.replace(' APP_RESOURCES)', ''' TRANSLATE_START)
  mkdir -p /mnt/m11-x64-root;mount -o noatime /dev/vdc /mnt/m11-x64-root
  mkdir -p /mnt/m11-x64-root/var/lib/zuno-translation
  gid=$(id -g zuno-translation)
  printf 'root:x:0:0:root:/root:/bin/sh\nzuno-translation:x:984:%s:Translation:/var/lib/zuno-translation:/usr/sbin/nologin\n' "$gid" > /mnt/m11-x64-root/etc/passwd
  printf 'root:x:0:\nzuno-translation:x:%s:\n' "$gid" > /mnt/m11-x64-root/etc/group
  mount -o remount,ro /mnt/m11-x64-root
  mountpoint -q /proc/sys/fs/binfmt_misc || mount -t binfmt_misc binfmt_misc /proc/sys/fs/binfmt_misc
  cat /etc/zunoos/m11-x64-binfmt.conf > /proc/sys/fs/binfmt_misc/register
  install -d -m700 -o984 -g$(id -g zuno-translation) /var/lib/zuno-translation
  install -m644 /usr/lib/zunoos/m11-translation-test /var/lib/zuno-translation/test.sh
  echo M11_TRANSLATION_LAYER_COST;du -sx --block-size=1 /mnt/m11-x64-root/usr /mnt/m11-x64-root/lib /mnt/m11-x64-root/bin /mnt/m11-x64-root/sbin /mnt/m11-x64-root/etc
  /usr/libexec/zuno-m11-qemu-x86_64 --version
  systemctl start --no-block zuno-m11-translation.service;;
 TRANSLATE_FINISH)
  echo M11_TRANSLATION_FINISH_BEGIN
  systemctl show zuno-m11-translation.service -p MemoryPeak -p MemoryCurrent -p MemoryMax -p CPUUsageNSec -p Result -p ExecMainStatus
  cg=$(systemctl show zuno-m11-translation.service -p ControlGroup --value)
  if [ -n "$cg" ] && [ -f "/sys/fs/cgroup$cg/memory.events" ];then echo M11_TRANSLATION_MEMORY_EVENTS;cat "/sys/fs/cgroup$cg/memory.events";fi
  for n in $(seq 1 60);do state=$(systemctl show zuno-m11-translation.service -p ActiveState --value);case "$state" in inactive|failed)break;;esac;sleep 1;done
  echo M11_TRANSLATION_FINAL_STATE=$state
  systemctl show zuno-m11-translation.service -p Result -p ExecMainStatus -p MemoryPeak
  alive=0;for p in /proc/[0-9]*;do u=$(awk '/^Uid:/{print $2}' "$p/status" 2>/dev/null || :);if [ "$u" = 984 ];then echo M11_TRANSLATION_FINAL_PROCESS pid=${p##*/};alive=1;fi;done
  [ "$alive" != 0 ] || echo M11_TRANSLATION_FINAL_ZERO_PROCESSES
  echo M11_TRANSLATION_FINISH_END;;
 TRANSLATE_DIAGNOSTICS)
  systemctl --no-pager --full status zuno-m11-translation.service || :
  systemctl show zuno-m11-translation.service -p MemoryPeak -p MemoryCurrent -p CPUUsageNSec -p Result -p ExecMainStatus
  journalctl -b --no-pager -u zuno-m11-translation.service -n100 || :
  alive=0;for p in /proc/[0-9]*;do u=$(awk '/^Uid:/{print $2}' "$p/status" 2>/dev/null || :);if [ "$u" = 984 ];then echo M11_TRANSLATION_PROCESS pid=${p##*/};alive=1;fi;done
  [ "$alive" != 0 ] || echo M11_TRANSLATION_ZERO_PROCESSES
  echo M11_TRANSLATION_DIAGNOSTICS_END;;
 APP_RESOURCES)''');p.write_text(s)
PY
install -m755 tests/m11/translation-test.sh "$r/usr/lib/zunoos/m11-translation-test"
install -m644 tests/m11/zuno-m11-translation.service "$r/etc/systemd/system/"
systemd-analyze --root="$r" verify zuno-m11-translation.service
chroot "$r" /usr/lib/systemd/systemd-update-done
sync -f "$r";umount "$r";e2fsck -fn "$L"
