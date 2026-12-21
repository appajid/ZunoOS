#!/bin/bash
set -eu
E=evidence/m13-r7
until [ -f "$E/arm64-audit.exit" ] && [ -f "$E/amd64-audit.exit" ] && [ -f "$E/prepared-readback.json" ];do sleep 5;done
python3 scripts/m13-gpu-readback.py > "$E/artifact-readback.log" 2>&1
