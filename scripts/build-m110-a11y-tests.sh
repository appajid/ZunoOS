#!/bin/sh
set -eu
arch=$1;sdk=/var/tmp/zuno-compiler.m4-$arch
mkdir -p "$sdk/a11y-integration"
cp hardware-native/accessibility-broker.cpp tests/m10.10/a11y-client.cpp "$sdk/a11y-integration/"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -flto -Wl,-z,max-page-size=4096,-z,separate-code -Wall -Wextra -Werror /a11y-integration/accessibility-broker.cpp -o /tmp/zuno-accessibility-broker $(pkg-config --cflags --libs gio-2.0);strip /tmp/zuno-accessibility-broker'
cp "$sdk/tmp/zuno-accessibility-broker" "build/m10.10-final-$arch/"
cp tests/m10.10/a11y-gui.cpp tests/m10.10/a11y-denied.cpp "$sdk/a11y-integration/"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror /a11y-integration/a11y-gui.cpp -o /tmp/m110-a11y-gui $(pkg-config --cflags --libs atspi-2 gobject-2.0); c++ -std=c++20 -Os -Wall -Wextra -Werror /a11y-integration/a11y-denied.cpp -o /tmp/m110-a11y-denied $(pkg-config --cflags --libs dbus-1);strip /tmp/m110-a11y-gui /tmp/m110-a11y-denied'
cp "$sdk/tmp/m110-a11y-gui" "$sdk/tmp/m110-a11y-denied" "build/m10.10-final-$arch/"
