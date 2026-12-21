#!/bin/sh
set -eu
s=/var/tmp/zuno-compiler.m4-arm64/src-weston-m110
sed -n '/^shell_destroy(struct wl_listener/,/^}/p' "$s/desktop-shell/shell.c" > evidence/m14.4-r1/shell-destroy-before.c
grep -nE 'layer_fini|layer_init|struct weston_layer' "$s/desktop-shell/shell.c" > evidence/m14.4-r1/shell-layers.txt
grep -nE 'weston_layer_fini' "$s/libweston/compositor.c" > evidence/m14.4-r1/layer-fini-location.txt
