#!/bin/sh
# Fixed disposable test cases only. Each result is audited before reuse/deletion.
set -eu
for item in arm64:failed-boot arm64:interrupted amd64:bad-signature amd64:wrong-arch amd64:valid amd64:failed-boot amd64:interrupted;do
 arch=${item%:*};case=${item#*:};label=$arch-$case
 n=0
 while [ ! -f "evidence/m9/$label.json" ];do sleep 1;n=$((n+1));[ "$n" -lt 2400 ];done
 python3 scripts/m9-case-storage.py audit "$arch" "$case" "$label" > "evidence/m9/audit-$label.log" 2>&1 || { touch "evidence/m9/$label.audit-failed";exit 1; }
 touch "evidence/m9/$label.audit-done"
done
