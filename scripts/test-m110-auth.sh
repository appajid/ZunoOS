#!/bin/sh
set -eu
arch=$1;sdk=/var/tmp/zuno-compiler.m4-$arch
cp tests/m10.10/auth.cpp "$sdk/tests-m110/auth.cpp"
cp config/desktop/pam-unlock "$sdk/etc/pam.d/zuno-unlock"
printf 'zuno:ZunoTest42\n' | chroot "$sdk" chpasswd
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror /tests-m110/auth.cpp -o /out-m110/auth-test; /out-m110/auth-test /out-m110/zuno-unlock-r5'

long=$(printf '%0128d' 0 | tr 0 a)
printf 'zuno:%s\n' "$long" | chroot "$sdk" chpasswd
chroot "$sdk" env VALID_PASSWORD="$long" /out-m110/auth-test /out-m110/zuno-unlock-r5
printf 'zuno:ZunoTest42\n' | chroot "$sdk" chpasswd
echo M110_AUTH_BOUNDARY_VERIFIED cases=30
