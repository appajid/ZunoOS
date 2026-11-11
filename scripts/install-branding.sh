#!/bin/sh
# Install user-supplied SVG masters into an offline development image.
set -eu
[ "$(uname -s)" = Linux ] || exit 1
[ "$#" = 1 ] || exit 2
out=$1
case "$out" in /var/tmp/zuno-m2fsck-amd64|/var/tmp/zuno-m2-final-arm64) ;; *) exit 2 ;; esac
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
(cd "$out" && sha256sum -c SHA256SUMS)
commands=$(mktemp); issue=$(mktemp); extracted=$(mktemp)
trap 'rm -f "$commands" "$issue" "$extracted"' EXIT
printf 'ZunoOS console prototype \\n \\l\n' > "$issue"
printf 'mkdir /usr/share/zunoos\nmkdir /usr/share/zunoos/branding\n' > "$commands"
for source in "$repo"/assets/branding/original/*.svg; do
    printf 'write %s /usr/share/zunoos/branding/%s\n' "$source" "$(basename "$source")" >> "$commands"
done
printf 'rm /etc/issue\nwrite %s /etc/issue\nrm /etc/issue.net\nwrite %s /etc/issue.net\n' "$issue" "$issue" >> "$commands"
printf 'rm /etc/initramfs-tools/conf.d/zuno-root\nwrite %s/config/initramfs-root.conf /etc/initramfs-tools/conf.d/zuno-root\n' "$repo" >> "$commands"
debugfs -w -f "$commands" "$out/rootfs.ext4"
for source in "$repo"/assets/branding/original/*.svg; do
    debugfs -R "cat /usr/share/zunoos/branding/$(basename "$source")" "$out/rootfs.ext4" > "$extracted"
    cmp "$source" "$extracted"
done
debugfs -R 'cat /etc/issue' "$out/rootfs.ext4" > "$extracted"
cmp "$issue" "$extracted"
e2fsck -fn "$out/rootfs.ext4"
(cd "$out" && sha256sum vmlinuz initrd.img rootfs.ext4 packages.tsv build.env > SHA256SUMS)
printf 'BRANDING_VERIFIED=%s\n' "$out"
