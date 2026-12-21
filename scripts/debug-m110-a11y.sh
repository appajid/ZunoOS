#!/bin/sh
set -eu
sdk=/var/tmp/zuno-compiler.m4-arm64
chroot "$sdk" sh -c 'c++ -std=c++20 -g -O1 -fsanitize=address,undefined -fno-omit-frame-pointer -I/a11y-prototype /a11y-prototype/a11y-server.cpp /a11y-prototype/accessibility.cpp -o /tmp/m110-a11y-asan $(pkg-config --cflags --libs atk-bridge-2.0 atk gobject-2.0)'
chroot "$sdk" env ASAN_OPTIONS=detect_leaks=0:allow_addr2line=1 XDG_RUNTIME_DIR=/tmp/a11y-sdk GSETTINGS_BACKEND=memory dbus-run-session -- sh -c 'timeout 12 /tmp/m110-a11y-asan; echo SERVER_STATUS=$?'
