#!/bin/bash
# Boot a built image's live system in QEMU and take a screenshot of the desktop.
#
#   tests/vm/boot-live.sh amd64|arm64 BUILD_DIR OUT_DIR [seconds]
#
# Uses QEMU's software CPU, so a boot takes a few minutes. The serial console
# log and screenshots go to OUT_DIR.
set -euo pipefail
arch=${1:?}; build=$(cd "${2:?}" && pwd -P); out=${3:?}; wait=${4:-240}
mkdir -p "$out"; out=$(cd "$out" && pwd -P)
case "$arch" in
  amd64) qemu=(qemu-system-x86_64 -machine q35 -cpu max) console=ttyS0 ;;
  arm64) qemu=(qemu-system-aarch64 -machine virt -cpu max) console=ttyAMA0 ;;
  *) exit 64 ;;
esac
qmp=$out/qmp.sock
cp --reflink=auto "$build/live.img" "$out/live.img"
"${qemu[@]}" -m 3072 -smp 2 -nodefaults -no-user-config -display none \
  -kernel "$build/vmlinuz" -initrd "$build/initrd.img" \
  -append "boot=live components quiet console=$console" \
  -drive file="$out/live.img",if=virtio,format=raw,snapshot=on \
  -device virtio-gpu-pci -device virtio-keyboard-pci -device virtio-tablet-pci \
  -netdev user,id=n -device virtio-net-pci,netdev=n \
  -audiodev none,id=snd -device intel-hda -device hda-duplex,audiodev=snd \
  -serial file:"$out/serial.log" -qmp unix:"$qmp",server=on,wait=off &
pid=$!
trap 'kill $pid 2>/dev/null || true' EXIT
shot() {  # shot NAME: QMP screendump to OUT_DIR/NAME.ppm, then PNG if Pillow exists
  python3 - "$qmp" "$out/$1.ppm" <<'PY'
import json, socket, sys
s = socket.socket(socket.AF_UNIX); s.connect(sys.argv[1]); f = s.makefile('rw')
f.readline()
for cmd in ({"execute": "qmp_capabilities"}, {"execute": "screendump", "arguments": {"filename": sys.argv[2]}}):
    f.write(json.dumps(cmd) + "\n"); f.flush(); f.readline()
PY
  python3 -c "from PIL import Image; import sys; Image.open(sys.argv[1]).save(sys.argv[2])" \
    "$out/$1.ppm" "$out/$1.png" 2>/dev/null && rm -f "$out/$1.ppm" || true
}
for ((t = 30; t <= wait; t += 30)); do
  sleep 30
  kill -0 $pid 2>/dev/null || { echo "QEMU exited" >&2; exit 1; }
  shot "t$t"
done
echo "BOOT_DONE screenshots=$(ls "$out"/t*.png 2>/dev/null | wc -l) log=$out/serial.log"
