#!/bin/bash
set -euo pipefail
cd /mnt/zuno
bash scripts/build-c1-tools-r1.sh > evidence/c1-r1/install-tools-build.log 2>&1
python3 scripts/prepare-c1-template-r1.py > evidence/c1-r1/prepare-install.log 2>&1
echo C1_INSTALL_FIXTURES_READY
