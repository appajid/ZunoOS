#!/bin/sh
# Run only inside the disposable Debian build VM as root.
set -eu
[ "$(uname -s)" = Linux ] && [ "$(id -u)" = 0 ] || exit 1
case "$(systemd-detect-virt)" in qemu|kvm) ;; *) echo 'requires the disposable QEMU builder' >&2; exit 1 ;; esac
mkdir -p /mnt/zuno
mountpoint -q /mnt/zuno || mount -t 9p -o trans=virtio,version=9p2000.L zuno /mnt/zuno
[ "$(findmnt -n -o SOURCE /mnt/zuno)" = zuno ] && [ -f /mnt/zuno/config/builder.lock ] || { echo 'ZunoOS builder share missing' >&2; exit 1; }
export DEBIAN_FRONTEND=noninteractive
apt-get -o Dir::Etc::sourcelist=/mnt/zuno/config/builder.sources.list -o Dir::Etc::sourceparts=- update
apt-get -o Dir::Etc::sourcelist=/mnt/zuno/config/builder.sources.list -o Dir::Etc::sourceparts=- install -y --no-install-recommends mmdebstrap ca-certificates e2fsprogs \
  qemu-user-static binfmt-support arch-test cloud-guest-utils
systemctl restart systemd-binfmt
arch-test arm64
arch-test amd64
mkdir -p /mnt/zuno/evidence /mnt/zuno/build
dpkg-query -W mmdebstrap ca-certificates e2fsprogs qemu-user qemu-user-binfmt arch-test > /mnt/zuno/evidence/builder-packages.tsv
printf 'Builder ready. Expand /dev/vda1 with growpart and resize2fs before building images.\n'

