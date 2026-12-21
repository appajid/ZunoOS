#!/bin/bash
set -eu
for a in arm64 amd64;do
 for c in user recovery update badboot module-reload signature-rejected;do
 if [ -f evidence/m14.1/$a-$c-audit.exit ];then [ "$(cat evidence/m14.1/$a-$c-audit.exit)" = 0 ];continue;fi
  until [ -f evidence/m14.1/$a-$c-runtime.exit ];do sleep 3;done
  [ "$(cat evidence/m14.1/$a-$c-runtime.exit)" = 0 ]
  log=evidence/m14.1/$a-$c-audit.log
  if sh scripts/audit-m14-r2-disk.sh "$a" "$c" > "$log" 2>&1 && python3 scripts/audit-m14-r2-gpt.py "$a" "$c" >> "$log" 2>&1 && python3 scripts/audit-m14-r2-slots.py "$a" "$c" >> "$log" 2>&1;then echo 0 > evidence/m14.1/$a-$c-audit.exit;else echo $? > evidence/m14.1/$a-$c-audit.exit;exit 1;fi
 done
done
