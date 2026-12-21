#!/bin/bash
set -eu
for a in arm64 amd64;do
 until [ -f evidence/m14.2-r3/$a-updater-build.exit ];do sleep 2;done
 [ "$(cat evidence/m14.2-r3/$a-updater-build.exit)" = 0 ]
 for step in build-m142-r3-platform-package prepare-m142-r3-stage build-m142-r3-payloads;do
  if bash scripts/$step.sh "$a" > evidence/m14.2-r3/$a-$step.log 2>&1;then echo 0 > evidence/m14.2-r3/$a-$step.exit;else echo $? > evidence/m14.2-r3/$a-$step.exit;exit 1;fi
 done
 echo 0 > evidence/m14.2-r3/$a-payloads-ready.exit
done
