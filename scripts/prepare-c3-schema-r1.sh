#!/bin/bash
set -euo pipefail
repo=/mnt/zuno
base='/Volumes/Macintosh HD2/ZunoOS/private/C3-r1/schema-r1'
for arch in amd64 arm64; do
  for variant in schema1 legacy unknown; do
    image="$base/$arch/$variant.img"
    loop=$(losetup --find --show --partscan "$image")
    mountpoint=/mnt/c3work
    cleanup() { umount "$mountpoint" 2>/dev/null || true; losetup -d "$loop" 2>/dev/null || true; }
    trap cleanup EXIT
    mount "${loop}p3" "$mountpoint"
    cfg="$mountpoint/grub/grub.cfg"
    sed 's/@CONSOLE@/ttyS0/;s/zuno.m9=1/zuno.m9=1 zuno.m12=1 systemd.gpt_auto=0/' "$repo/config/updates/grub.cfg" > "$cfg"
    if [ "$arch" = arm64 ]; then
      sed -i '/^serial /d;s/terminal_input console serial/terminal_input console/;s/terminal_output console serial/terminal_output console/' "$cfg"
    fi
    envfile="$mountpoint/grub/grubenv"
    grub-editenv "$envfile" set 'ORDER=A B' A_OK=1 A_TRY=0 B_OK=0 B_TRY=0
    case "$variant" in
      schema1) grub-editenv "$envfile" set STATE_SCHEMA=1 ;;
      unknown) grub-editenv "$envfile" set STATE_SCHEMA=99 ;;
      legacy) grub-editenv "$envfile" unset STATE_SCHEMA ;;
    esac
    sync
    echo "PREPARED $arch $variant $(grub-editenv "$envfile" list | tr '\n' ' ')"
    cleanup
    trap - EXIT
  done
done
