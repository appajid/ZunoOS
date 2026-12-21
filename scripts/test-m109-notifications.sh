#!/bin/sh
set -eu
arch=$1;sdk=/var/tmp/zuno-compiler.m4-$arch
cp -a hardware-native "$sdk/src-notifications-m109"
mkdir -p "$sdk/tests-notifications-m109";cp tests/m10.9/*.cpp "$sdk/tests-notifications-m109/"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-notifications-m109 /tests-notifications-m109/server.cpp /src-notifications-m109/notifications.cpp -o /tmp/m109-server $(pkg-config --cflags --libs dbus-1 cairo); c++ -std=c++20 -Os -Wall -Wextra -Werror /tests-notifications-m109/client.cpp -o /tmp/m109-client $(pkg-config --cflags --libs dbus-1)'
chroot "$sdk" dbus-run-session -- sh -c '/tmp/m109-server & p=$!; trap "kill $p; wait $p || :" EXIT; sleep 1; /tmp/m109-client'
