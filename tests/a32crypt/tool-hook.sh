#!/bin/sh
set -eu
mode=$(cat /etc/cryptfault-mode)
if [ "$mode" = keyfail ] && [ "${1-}" = luksAddKey ];then
 echo CRYPT_INJECTED_KEY_ADD_FAILURE > /dev/console
 exit 42
fi
if [ "$mode" = headerfail ] && [ "${1-}" = luksHeaderBackup ];then
 echo CRYPT_INJECTED_HEADER_BACKUP_FAILURE > /dev/console
 exit 43
fi
exec /usr/lib/zunoos/cryptfault-real-cryptsetup "$@"
