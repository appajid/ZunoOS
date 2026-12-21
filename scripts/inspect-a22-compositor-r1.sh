#!/bin/bash
set -euo pipefail
cd /mnt/zuno
s=/var/tmp/zuno-compiler.m4-arm64/src-weston-m144-r3
ls /var/tmp/zuno-compiler.m4-arm64/src-weston* > evidence/a2.2-compositor-diag-r1/retained-weston.txt
for f in /var/tmp/zuno-compiler.m4-arm64/src-weston*/desktop-shell/shell.c;do if [ -f "$f" ];then echo "$f";fi;done > evidence/a2.2-compositor-diag-r1/source-paths.txt
command -v gdb > evidence/a2.2-compositor-diag-r1/compiler-gdb.txt || true
find /var/tmp/zuno-compiler.m4-arm64 -maxdepth 1 -name '*weston*' > evidence/a2.2-compositor-diag-r1/sdk-weston-dirs.txt
