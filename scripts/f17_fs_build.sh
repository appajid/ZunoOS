#!/bin/bash
# Disposable overlay builder. No access to a writable parent or physical media.
set -euo pipefail
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mountpoint -q /dev || mount -t devtmpfs dev /dev
mkdir -p /run/f17-build
mount -t tmpfs -o size=512m tmpfs /run/f17-build
cd /run/f17-build
mkdir root extra extra/scripts
for pair in b:good c:status8 d:missing e:incomplete f:status4 g:damaged; do
  letter=${pair%:*}
  mode=${pair#*:}
  disk=vd$letter
  dev=/dev/${disk}3
  test "$(cat /sys/block/$disk/serial)" = "f17-$mode"
  test "$(blkid -s LABEL -o value "$dev")" = C2ROOT
  test "$(blockdev --getro "$dev")" = 0
  if findmnt -rn -S "$dev"; then exit 21; fi
  mount -t ext4 "$dev" root
  initrd=root/boot/initrd.img
  test -f "$initrd"
  if [ "$mode" = good ]; then
    unmkinitramfs "$initrd" ir
    core=ir
    test ! -d ir/main || core=ir/main
    # Preserve the original local boot script except its rescue-root check.
    sha256sum "$initrd" "$core/scripts/local" "$core/scripts/functions"
    test "$(grep -Fc 'checkfs "${ROOT}" root "${FSTYPE}"' "$core/scripts/local")" = 1
    sed '/checkfs "${ROOT}" root "${FSTYPE}"/c\	. /scripts/zuno-rescue-root-check || { echo "Rescue check unavailable"; while :; do sleep 30; done; }' "$core/scripts/local" > extra/scripts/local
    grep -F '. /scripts/zuno-rescue-root-check' extra/scripts/local
    chmod 755 extra/scripts/local
    sh -n extra/scripts/local
    base64 -d >guard <<'GUARD'
@GUARD@
GUARD
    sh -n guard
    sha256sum guard
  fi
  check=extra/scripts/zuno-rescue-root-check
  if [ "$mode" = good ] || [ "$mode" = damaged ]; then
    cp guard "$check"
  else
    # Test-only executable target in a distinct child. No guest-controlled switch.
    sed 's|tool=/sbin/fsck.ext4|tool=/scripts/zuno-fault|' guard >"$check"
    if [ "$mode" != missing ]; then
      case "$mode" in
        status8) code=8 ;;
        status4) code=4 ;;
        incomplete) code=0 ;;
      esac
      printf '#!/bin/sh\necho "F17 simulated checker status %s"\nexit %s\n' "$code" "$code" >extra/scripts/zuno-fault
      if [ "$mode" = incomplete ]; then
        printf '#!/bin/sh\necho "e2fsck 1.47.2 (1-Jan-2025)"\necho "Pass 1: Checking inodes, blocks, and sizes"\nexit 0\n' >extra/scripts/zuno-fault
      fi
      chmod 755 extra/scripts/zuno-fault
    fi
  fi
  chmod 755 "$check"
  sh -n "$check"
  files=(scripts/local scripts/zuno-rescue-root-check)
  case "$mode" in status8|status4|incomplete) files+=(scripts/zuno-fault) ;; esac
  # Append an initramfs member on the private copy only.
  bytes=$(stat -c %s "$initrd")
  pad=$(( (4 - bytes % 4) % 4 ))
  if [ "$pad" != 0 ]; then head -c "$pad" /dev/zero >>"$initrd"; fi
  (cd extra; printf '%s\n' "${files[@]}" | cpio --quiet -o -H newc) >>"$initrd"
  echo "F17_VARIANT $mode"
  sha256sum "$initrd"
  sync
  umount root
  LC_ALL=C e2fsck -fn "$dev"
  if [ "$mode" = damaged ]; then
    # Change only the free-inode count on this disposable copy after unmount.
    test "$dev" = /dev/vdg3
    test "$(cat /sys/block/vdg/serial)" = f17-damaged
    if findmnt -rn -S "$dev"; then exit 22; fi
    free=$(LC_ALL=C dumpe2fs -h "$dev" 2>/dev/null | awk '/^Free inodes:/{print $3}')
    test "$free" -gt 2
    debugfs -w -R "set_super_value free_inodes_count $((free-1))" "$dev"
    sync
    rc=0
    LC_ALL=C e2fsck -fn "$dev" >damage.log 2>&1 || rc=$?
    cat damage.log
    grep -F "Free inodes count wrong" damage.log
    echo F17_DAMAGE_RC=$rc
    test "$rc" = 4 || test "$rc" = 0
    echo F17_REAL_EXT4_INCONSISTENCY
  fi
done
