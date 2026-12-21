#!/bin/bash
set -eu
for a in amd64;do
 for c in user recovery update badboot module-reload signature-rejected;do
  until [ -f evidence/m14.1-r3/$a-$c-runtime.exit ];do sleep 3;done
  [ "$(cat evidence/m14.1-r3/$a-$c-runtime.exit)" = 0 ]
  log=evidence/m14.1-r3/$a-$c-audit.log
  if sh scripts/audit-m14-r3-disk.sh "$a" "$c" > "$log" 2>&1 && python3 scripts/audit-m14-r3-gpt.py "$a" "$c" >> "$log" 2>&1 && python3 scripts/audit-m14-r3-slots.py "$a" "$c" >> "$log" 2>&1;then echo 0 > evidence/m14.1-r3/$a-$c-audit.exit;else echo $? > evidence/m14.1-r3/$a-$c-audit.exit;exit 1;fi
 done
done
