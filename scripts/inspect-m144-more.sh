#!/bin/sh
set -eu
s=/var/tmp/zuno-compiler.m4-arm64/src-weston-m110
sed -n '4650,4765p' "$s/desktop-shell/shell.c" > evidence/m14.4-r1/shell-cleanup-context.c
sed -n '/^desktop_shell_destroy_surface(/,/^}/p' "$s/desktop-shell/shell.c" > evidence/m14.4-r1/surface-destroy.c
sed -n '/^desktop_surface_removed(/,/^}/p' "$s/desktop-shell/shell.c" > evidence/m14.4-r1/surface-removed.c
grep -nE 'black_view|lock_surface|lock_layer' "$s/desktop-shell/shell.c" > evidence/m14.4-r1/special-views.txt
find /var/tmp/zuno-compiler.m4-arm64 -maxdepth 3 -name '*desktop-shell*' -o -name '*m110*' > evidence/m14.4-r1/module-build-paths.txt
