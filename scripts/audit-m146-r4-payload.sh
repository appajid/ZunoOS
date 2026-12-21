#!/bin/bash
set -euo pipefail
a=$1;D=build/m146-r4-$a;E=evidence/m14.6-r4
r=$(mktemp -d)
mount -t tmpfs -o size=512M,nodev,nosuid tmpfs "$r"
cleanup(){ umount "$r";rmdir "$r"; };trap cleanup EXIT
for v in v1 v2 badboot;do
 if [ "$v" = v1 ];then p=$D/root-v1.squashfs;else
  out=$r/extracted
  rm -rf "$out"
  mkdir "$out"
  rauc --keyring=build/m9-keys/trusted.cert.pem info "$D/bundles/$v.raucb"
  unsquashfs -cat "$D/bundles/$v.raucb" rootfs.squashfs > "$out/rootfs.squashfs"
  p=$out/rootfs.squashfs
  python3 - "$D" "$v" "$p" <<'CHECK'
from pathlib import Path
import hashlib,json,sys
D=Path(sys.argv[1]);r=json.loads((D/'payload-image-hashes.json').read_text())[sys.argv[2]];p=Path(sys.argv[3]);assert p.stat().st_size==r['bytes']
with p.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==r['sha256']
CHECK
 fi
 for name in virtio-gpu.ko;do
  unsquashfs -cat "$p" usr/lib/modules/7.3.4-zuno-m12/updates/zuno/$name > "$r/$name"
  cmp "$r/$name" build/m13-gpu-r2-$a/$name
 done
 if [ "$a" = amd64 ];then unsquashfs -cat "$p" usr/lib/modules/7.3.4-zuno-m12/updates/zuno/lpc_ich.ko > "$r/lpc.ko";cmp "$r/lpc.ko" build/m13-lpc-r3-amd64/lpc_ich.ko;fi
 for pair in 'etc/systemd/system/zuno-resume.service:config/hardware/zuno-resume-native.service' 'etc/systemd/journald.conf.d/m9.conf:config/hardware/zuno-journal-budget.conf' 'etc/sysctl.d/90-zuno-memory-budget.conf:config/hardware/zuno-memory-budget.conf';do
  unsquashfs -cat "$p" "${pair%%:*}" > "$r/config";cmp "$r/config" "${pair#*:}"
 done
 unsquashfs -cat "$p" boot/zuno-initrd > "$r/initrd";cmp "$r/initrd" "$D/initrd.img"
 unsquashfs -cat "$p" boot/zuno-vmlinuz > "$r/vmlinuz";cmp "$r/vmlinuz" build/m12-k734r2-stage-$a/vmlinuz
 if [ "$v" != badboot ];then unsquashfs -cat "$p" usr/lib/zunoos/zuno-shell > "$r/shell";cmp "$r/shell" build/m12-k734r2-$a/original-zuno-shell;fi
 unsquashfs -cat "$p" usr/lib/zunoos/zuno-update > "$r/updater";cmp "$r/updater" "$D/zuno-update"
 unsquashfs -cat "$p" usr/lib/zunoos/m9-test-agent > "$r/agent";cmp "$r/agent" tests/m146/agent-r4.sh
 for pair in 'etc/systemd/system/zuno-session.service.d/zz-m143-runtime.conf:config/session-isolation/session.conf' 'etc/systemd/system/zuno-app.service.d/zz-m143-runtime.conf:config/session-isolation/app.conf' 'usr/lib/zunoos/qa/session-isolation-r2:tests/m143/session-isolation-r2.sh';do
  unsquashfs -cat "$p" "${pair%%:*}" > "$r/config";cmp "$r/config" "${pair#*:}"
 done
 unsquashfs -cat "$p" usr/lib/zunoos/qa/runtime-probe > "$r/probe";cmp "$r/probe" "$D/runtime-probe"
 for pair in 'usr/lib/zunoos/compositor/desktop-shell.so:desktop-shell.so';do
  unsquashfs -cat "$p" "${pair%%:*}" > "$r/module";cmp "$r/module" "$D/${pair#*:}"
 done
 unsquashfs -cat "$p" etc/systemd/system/zuno-session.service.d/zz-m144-compositor.conf > "$r/module-policy";cmp "$r/module-policy" config/desktop/compositor-m144.conf
 original=$(unsquashfs -ls "$p" | sed -n 's@^squashfs-root/\(usr/lib/.*/weston/desktop-shell.so\)$@\1@p')
 test -n "$original"
 unsquashfs -cat "$p" "$original" > "$r/original-module";cmp "$r/original-module" build/m10.10-final-$a/desktop-shell.so
 unsquashfs -cat "$p" usr/lib/zunoos/qa/session-isolation-m144-r3 > "$r/helper";cmp "$r/helper" tests/m144/session-isolation-r3.sh
 for pair in 'etc/systemd/system/zuno-session-guard.service:config/session-lifecycle/guard.service' 'etc/systemd/system/zuno-session.service.d/zz-m145-lifecycle.conf:config/session-lifecycle/session.conf' 'usr/lib/zunoos/qa/session-lifecycle-m145-r2:tests/m145/lifecycle-r2.sh';do
  unsquashfs -cat "$p" "${pair%%:*}" > "$r/lifecycle";cmp "$r/lifecycle" "${pair#*:}"
 done
 unsquashfs -cat "$p" etc/zunoos/session-bus.conf > "$r/bus-policy";cmp "$r/bus-policy" config/session-bus-policy/session-bus-r4.conf
 unsquashfs -cat "$p" usr/lib/zunoos/qa/bus-policy-m146-r4 > "$r/bus-helper";cmp "$r/bus-helper" tests/m146/bus-policy-r4.sh
 unsquashfs -cat "$p" usr/lib/zunoos/qa/notify-owner-m146-r4 > "$r/owner";cmp "$r/owner" build/m146-r4-$a/notify-owner
 echo M146_BUS_COMPONENTS_VERIFIED
 echo M145_LIFECYCLE_COMPONENTS_VERIFIED
 echo M144_COMPOSITOR_COMPONENTS_VERIFIED
 echo M143_ISOLATION_COMPONENTS_VERIFIED
 echo M14_PAYLOAD_COMPONENTS_VERIFIED "$a" "$v"
done

