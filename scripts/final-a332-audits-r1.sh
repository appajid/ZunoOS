#!/bin/bash
set -euo pipefail
cd /mnt/zuno
for a in arm64 amd64;do
 end=$((SECONDS+3600))
 while [ ! -f "evidence/a3.3.2-r1/$a-trust-r4-runtime.json" ];do [ "$SECONDS" -lt "$end" ];sleep 1;done
 python3 scripts/audit-a332-state-r3.py "$a" trust
 echo A332_STOPPED_STATE_PASS "$a"
done
losetup --list > evidence/a3.3.2-r1/compiler-loops-after.txt
findmnt -rn > evidence/a3.3.2-r1/compiler-mounts-after.txt
if grep -E 'a332|zuno-compiler.m4-(arm64|amd64)/(run|proc|dev|sys|state/inbox|usr/lib/zunoos/a332)' evidence/a3.3.2-r1/compiler-mounts-after.txt;then exit 1;fi
echo A332_COMPILER_AUDITS_PASS
