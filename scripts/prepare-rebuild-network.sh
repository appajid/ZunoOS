#!/bin/bash
# Only for the retained custom-init compiler VM launched by start-storage-builder.py.
set -euo pipefail
[ "$(uname -s)" = Linux ] && [ "$(id -u)" = 0 ]
grep -q 'init=/usr/local/sbin/zuno-storage-init' /proc/cmdline
[ "$(readlink /etc/resolv.conf)" = ../run/systemd/resolve/stub-resolv.conf ]
ip link show enp0s1 >/dev/null
ip link set enp0s1 up
ip addr replace 10.0.2.15/24 dev enp0s1
ip route replace default via 10.0.2.2 dev enp0s1
mkdir -p /run/systemd/resolve
printf 'nameserver 10.0.2.3\n' > /run/systemd/resolve/stub-resolv.conf
getent ahostsv4 snapshot.debian.org >/dev/null
printf 'REBUILD_COMPILER_NETWORK_READY\n'
