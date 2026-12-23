#!/bin/bash
# shellcheck disable=SC2054  # QEMU options are comma-separated on purpose
# Start an installed ZunoOS disk in QEMU, as a computer would: UEFI firmware,
# the ZunoOS loader, the disk password prompt, then the login screen.
#
#   tests/vm/boot-disk.sh amd64|arm64 DISK_IMAGE OUT_DIR
#
# Environment as in boot-live.sh: ACCEL=hvf|kvm, SHOW=cocoa|gtk. The disk
# password must be typed in the window, so this is meant to run with SHOW.
# The disk image is changed, as a real disk would be. The keyboard and mouse
# are USB devices, as on a PC, so the disk password prompt can be typed into.
set -euo pipefail
arch=${1:?amd64 or arm64}; disk=${2:?disk image}; out=${3:?output directory}
accel=${ACCEL:-tcg}; show=${SHOW:-none}
[ -f "$disk" ] || { echo "no disk image at $disk" >&2; exit 1; }
mkdir -p "$out"; out=$(cd "$out" && pwd -P)
cpu=max; [ "$accel" = tcg ] || cpu=host
first() { for f in "$@"; do [ -f "$f" ] && { echo "$f"; return; }; done; return 1; }
tmp=$(mktemp -d /tmp/zuno-disk.XXXXXX); pid=
trap '[ -z "$pid" ] || kill "$pid" 2>/dev/null || true; rm -rf "$tmp"' EXIT
case "$arch" in
  arm64)
    fw=$(first /opt/homebrew/share/qemu/edk2-aarch64-code.fd /usr/local/share/qemu/edk2-aarch64-code.fd \
               /usr/share/qemu-efi-aarch64/QEMU_EFI.fd /usr/share/AAVMF/AAVMF_CODE.fd) ||
      { echo "UEFI firmware for ARM64 not found (Homebrew qemu, or Debian qemu-efi-aarch64)" >&2; exit 1; }
    qemu=(qemu-system-aarch64 -machine virt -bios "$fw" -boot menu=on,splash-time=0) ;;
  amd64)
    if fw=$(first /usr/share/ovmf/OVMF.fd); then
      qemu=(qemu-system-x86_64 -machine q35 -bios "$fw" -boot menu=on,splash-time=0)
    else
      code=$(first /opt/homebrew/share/qemu/edk2-x86_64-code.fd /usr/local/share/qemu/edk2-x86_64-code.fd) ||
        { echo "UEFI firmware for x86-64 not found (Homebrew qemu, or Debian ovmf)" >&2; exit 1; }
      cp "$(dirname "$code")/edk2-i386-vars.fd" "$tmp/vars.fd"
      qemu=(qemu-system-x86_64 -machine q35 -drive if=pflash,format=raw,readonly=on,file="$code"
            -drive if=pflash,format=raw,file="$tmp/vars.fd")
    fi
    ;;
  *) exit 64 ;;
esac
echo "Starting $disk with $fw$(printf '%s' "${code:-}")"
"${qemu[@]}" -accel "$accel" -cpu "$cpu" -m 3072 -smp 2 -nodefaults -no-user-config -display "$show" \
  -drive file="$disk",if=virtio,format=raw \
  -device virtio-gpu-pci -device qemu-xhci -device usb-kbd -device usb-tablet \
  -netdev user,id=n -device virtio-net-pci,netdev=n \
  -audiodev none,id=snd -device intel-hda -device hda-duplex,audiodev=snd \
  -serial file:"$out/serial.log" &
pid=$!
echo "The VM is open. Type the disk password in its window when asked. Serial log: $out/serial.log"
wait "$pid" || true; pid=
