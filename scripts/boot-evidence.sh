#!/bin/sh
set -eu
printf '\nNOVAOS_BOOT_OK arch=%s\n' "$(uname -m)"
printf 'kernel=%s\n' "$(uname -r)"
cat /etc/os-release
printf '\nNOVAOS_MEMORY\n'
cat /proc/meminfo
printf '\nNOVAOS_SERVICES\n'
systemctl --failed --no-legend --no-pager
printf '\nNOVAOS_BOOT_EVIDENCE_END\n'

