#!/bin/sh
# Create a fresh disposable ARM64 development VM. Never attaches host disks.
set -eu
[ "$#" = 3 ] || { echo 'usage: start-builder.sh <verified-base.qcow2> <new-overlay.qcow2> <arm64-uefi.fd>' >&2; exit 2; }
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
base=$(CDPATH= cd -- "$(dirname -- "$1")" && pwd)/$(basename -- "$1")
overlay=$2
firmware=$3
case "$repo$base$overlay$firmware" in *,*) echo 'QEMU paths cannot contain commas' >&2; exit 2 ;; esac
[ -f "$base" ] && [ -f "$firmware" ] || { echo 'base image or firmware missing' >&2; exit 1; }
[ ! -e "$overlay" ] || { echo 'choose a new overlay path' >&2; exit 1; }
expected=$(sed -n 's/^sha512=//p' "$repo/config/builder.lock")
actual=$(shasum -a 512 "$base")
actual=${actual%% *}
[ "$actual" = "$expected" ] || { echo 'builder checksum mismatch' >&2; exit 1; }
qemu-img create -f qcow2 -F qcow2 -b "$base" "$overlay" 12G
if [ "$(uname -s)" = Darwin ] && [ "$(uname -m)" = arm64 ]; then
  accel=hvf; cpu=host
else
  accel=tcg; cpu=cortex-a72
fi
exec qemu-system-aarch64 -machine "virt,accel=$accel" -cpu "$cpu" -smp 2 -m 2048 \
  -bios "$firmware" -drive "file=$overlay,format=qcow2,if=virtio" \
  -netdev user,id=net0 -device virtio-net-pci,netdev=net0 \
  -virtfs "local,path=$repo,mount_tag=zuno,security_model=none,id=zuno" -nographic

