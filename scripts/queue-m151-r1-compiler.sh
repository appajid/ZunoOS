#!/bin/bash
set -euo pipefail
E=evidence/m15.1-r1
python3 scripts/m151-r1-compiler-queues.py --baseline
cp /var/tmp/zuno-compiler.m4-arm64/src-m151-preflight-r1/hardware-native/skin.hpp "$E/preflight-r1-skin.hpp"
if bash scripts/build-m151-r1-queue.sh > "$E/compiler-build.log" 2>&1;then echo 0 > "$E/compiler-build.exit";else echo $? > "$E/compiler-build.exit";exit 1;fi
if bash scripts/audit-m151-r1-queue.sh > "$E/compiler-audits.log" 2>&1;then echo 0 > "$E/compiler-audit-queue.exit";else echo $? > "$E/compiler-audit-queue.exit";exit 1;fi
