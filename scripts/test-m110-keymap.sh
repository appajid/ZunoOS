#!/bin/sh
set -eu
arch=$1;sdk=/var/tmp/zuno-compiler.m4-$arch
cp tests/m10.10/keymap.cpp "$sdk/tests-m110-r7/keymap.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m110-r7 /tests-m110-r7/keymap.cpp -o /out-m110-r7/keymap-test $(pkg-config --cflags --libs xkbcommon); /out-m110-r7/keymap-test'
