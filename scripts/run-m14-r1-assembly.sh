#!/bin/bash
set -eu
for a in arm64 amd64;do
 for step in build-m14-r1-platform-package prepare-m14-r1-stage build-m14-r1-payloads;do
  if bash scripts/$step.sh "$a" > evidence/m14.1/$a-$step.log 2>&1;then echo 0 > evidence/m14.1/$a-$step.exit;else echo $? > evidence/m14.1/$a-$step.exit;exit 1;fi
 done
 if python3 scripts/assemble-m14-r1-disk.py "$a" > evidence/m14.1/$a-assemble-disk.log 2>&1;then echo 0 > evidence/m14.1/$a-ready.exit;else echo $? > evidence/m14.1/$a-ready.exit;exit 1;fi
done
