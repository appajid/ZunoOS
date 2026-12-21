#!/bin/bash
set -euo pipefail
a=$1;D=build/m14-r2-$a;E=evidence/m14.1
r=$(mktemp -d);trap 'rm -rf "$r"' EXIT
for v in v1 v2 badboot;do
 p=$D/root-$v.squashfs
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
 echo M14_PAYLOAD_COMPONENTS_VERIFIED "$a" "$v"
done
