#!/bin/bash
set -eu
E=evidence/m13-r3
until [ -f "$E/arm64-audit.exit" ] && [ -f "$E/amd64-audit.exit" ] && [ -f "$E/prepared-readback.json" ];do sleep 5;done
python3 scripts/m13-readback.py > "$E/artifact-readback.log" 2>&1
until [ -f evidence/m13-r4/amd64-audit.exit ];do sleep 5;done
python3 scripts/m13-supplement-readback.py > "$E/supplemental-readback.log" 2>&1
