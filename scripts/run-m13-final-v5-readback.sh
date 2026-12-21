#!/bin/bash
set -eu
until [ -f evidence/m13-r14/arm64-audit.exit ] && [ -f evidence/m13-r16/amd64-audit.exit ] && [ -f evidence/m13-final/early-readback.json ];do sleep 5;done
python3 scripts/m13-final-v5-readback.py > evidence/m13-final/artifact-readback.log 2>&1
