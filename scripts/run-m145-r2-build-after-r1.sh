#!/bin/bash
set -euo pipefail
[ "$(cat evidence/m14.5-r1/compiler-build.exit)" = 0 ]
bash scripts/build-m145-r2-queue.sh > evidence/m14.5-r2/compiler-build.log 2>&1
