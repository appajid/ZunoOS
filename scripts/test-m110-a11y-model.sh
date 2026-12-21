#!/bin/sh
set -eu
arch=$1;sdk=/var/tmp/zuno-compiler.m4-$arch
mkdir -p "$sdk/a11y-prototype";cp hardware-native/accessibility* "$sdk/a11y-prototype/";cp tests/m10.10/a11y-*.cpp "$sdk/a11y-prototype/"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/a11y-prototype /a11y-prototype/a11y-server.cpp /a11y-prototype/accessibility.cpp -o /tmp/m110-a11y-server $(pkg-config --cflags --libs atk-bridge-2.0 atk gobject-2.0); c++ -std=c++20 -Os -Wall -Wextra -Werror /a11y-prototype/a11y-client.cpp -o /tmp/m110-a11y-client $(pkg-config --cflags --libs atspi-2 gobject-2.0)'
mkdir -p "$sdk/tmp/a11y-sdk";chmod 700 "$sdk/tmp/a11y-sdk"
# Force accessibility on in the isolated compiler fixture, never a host service.
sed -i 's@Exec=.*at-spi-bus-launcher.*@Exec=/usr/libexec/at-spi-bus-launcher --launch-immediately --a11y=1@' "$sdk/usr/share/dbus-1/services/org.a11y.Bus.service"
chroot "$sdk" env XDG_RUNTIME_DIR=/tmp/a11y-sdk GSETTINGS_BACKEND=memory dbus-run-session -- sh -c '/tmp/m110-a11y-server & p=$!;trap "kill $p; wait $p || :" EXIT;sleep 1;/tmp/m110-a11y-client'
