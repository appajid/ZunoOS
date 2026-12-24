#!/bin/bash
# Boot a built image's live system in QEMU and take screenshots of the desktop.
#
#   tests/vm/boot-live.sh amd64|arm64 BUILD_DIR OUT_DIR [seconds]
#
# Optional environment:
#   ACCEL=hvf|kvm  hardware acceleration (same architecture as the host only).
#                  The default is QEMU's software CPU, which takes minutes.
#   SHOW=cocoa|gtk show the VM in a window and keep it open until it is closed.
#   TARGET=FILE    also attach FILE as an empty disk to install onto (created,
#                  sparse, at 24 GB if missing). Start it later with boot-disk.sh.
#
# The serial log and screenshots go to OUT_DIR. The image is never modified.
# Works on Linux and on macOS (bash 3.2).
set -euo pipefail
arch=${1:?amd64 or arm64}; build=$(cd "${2:?build directory}" && pwd -P); out=${3:?output directory}; wait=${4:-240}
accel=${ACCEL:-tcg}; show=${SHOW:-none}
mkdir -p "$out"; out=$(cd "$out" && pwd -P)
cpu=max; [ "$accel" = tcg ] || cpu=host
case "$arch" in
  amd64) qemu=(qemu-system-x86_64 -machine q35) console=ttyS0 ;;
  arm64) qemu=(qemu-system-aarch64 -machine virt) console=ttyAMA0 ;;
  *) exit 64 ;;
esac
target_args=()
if [ -n "${TARGET:-}" ]; then
  [ -e "$TARGET" ] || { mkdir -p "$(dirname "$TARGET")"; truncate -s 24G "$TARGET" 2>/dev/null || mkfile -n 24g "$TARGET"; }
  # shellcheck disable=SC2054
  target_args=(-drive file="$TARGET",if=virtio,format=raw,cache=unsafe)
  echo "Install target: $TARGET"
fi
# A short path: macOS limits socket paths to 104 characters.
tmp=$(mktemp -d /tmp/zuno-vm.XXXXXX); qmp=$tmp/qmp.sock; pid=
trap '[ -z "$pid" ] || kill "$pid" 2>/dev/null || true; rm -rf "$tmp"' EXIT
"${qemu[@]}" -accel "$accel" -cpu "$cpu" -m 3072 -smp 2 -nodefaults -no-user-config -display "$show" \
  -kernel "$build/vmlinuz" -initrd "$build/initrd.img" \
  -append "boot=live components fstab=no quiet console=$console systemd.journald.forward_to_console=1" \
  -drive file="$build/live.img",if=virtio,format=raw,snapshot=on \
  ${target_args[@]+"${target_args[@]}"} \
  -device virtio-gpu-pci -device virtio-keyboard-pci -device virtio-tablet-pci \
  -netdev user,id=n -device virtio-net-pci,netdev=n \
  -audiodev none,id=snd -device intel-hda -device hda-duplex,audiodev=snd \
  -serial file:"$out/serial.log" -qmp unix:"$qmp",server=on,wait=off &
pid=$!
shot() {  # shot NAME: write OUT_DIR/NAME.png through QMP
  python3 - "$qmp" "$out/$1.png" <<'PY'
import json, socket, sys
s = socket.socket(socket.AF_UNIX); s.connect(sys.argv[1]); f = s.makefile('rw')
f.readline()
for cmd in ({"execute": "qmp_capabilities"},
            {"execute": "screendump", "arguments": {"filename": sys.argv[2], "format": "png"}}):
    f.write(json.dumps(cmd) + "\n"); f.flush()
    while True:
        r = json.loads(f.readline())
        if "error" in r: sys.exit("screenshot: " + r["error"]["desc"])
        if "return" in r: break
PY
}
n=0
for ((t = 30; t <= wait; t += 30)); do
  sleep 30
  kill -0 "$pid" 2>/dev/null || { pid=; echo "QEMU exited early; see $out/serial.log" >&2; exit 1; }
  if shot "t$t"; then n=$((n + 1)); fi
done
echo "BOOT_DONE screenshots=$n log=$out/serial.log"
[ $n -gt 0 ] || exit 1
if [ "$show" != none ]; then
  echo "The VM stays open. Close its window when you are done."
  wait "$pid" || true; pid=
fi
