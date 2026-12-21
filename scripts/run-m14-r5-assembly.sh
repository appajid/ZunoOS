#!/bin/bash
set -eu
for a in arm64 amd64;do
 until [ -f evidence/m14.1-r5/$a-updater-build.exit ];do sleep 2;done
 [ "$(cat evidence/m14.1-r5/$a-updater-build.exit)" = 0 ]
 for step in build-m14-r5-platform-package prepare-m14-r5-stage build-m14-r5-payloads;do
  if bash scripts/$step.sh "$a" > evidence/m14.1-r5/$a-$step.log 2>&1;then echo 0 > evidence/m14.1-r5/$a-$step.exit;else echo $? > evidence/m14.1-r5/$a-$step.exit;exit 1;fi
 done
 echo 0 > evidence/m14.1-r5/$a-payloads-ready.exit
done
