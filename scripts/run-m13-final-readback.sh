#!/bin/bash
set -eu
until [ -f evidence/m13-r7/arm64-audit.exit ] && [ -f evidence/m13-r8/amd64-audit.exit ] && [ -f evidence/m13-r7/prepared-readback.json ] && [ -f evidence/m13-r8/prepared-readback.json ];do sleep 5;done
python3 scripts/m13-final-readback.py > evidence/m13-final/artifact-readback.log 2>&1
