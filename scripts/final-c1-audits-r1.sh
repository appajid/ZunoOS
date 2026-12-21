#!/bin/bash
set -euo pipefail
cd /mnt/zuno
python3 scripts/prepare-c1-QA-arm-r2.py
exec bash scripts/final-c1-audits-r2.sh
