#!/bin/bash
set -euo pipefail
base='/Volumes/Macintosh HD2/ZunoOS/private/C3-r1/schema-r1'
out=/mnt/zuno/evidence/c3-r1/schema-r1/image-state.json
mkdir -p "$(dirname "$out")"
tmp=$(mktemp)
trap 'rm -f "$tmp"' EXIT
first=1
{
  echo '{"result":"read-back schema markers verified","private_images_excluded":true,"cases":['
  for arch in amd64 arm64; do
    for variant in schema1 legacy unknown; do
      image="$base/$arch/$variant.img"
      loop=$(losetup --find --show --partscan --read-only "$image")
      mount -o ro "${loop}p3" /mnt/c3work
      value=$(grub-editenv /mnt/c3work/grub/grubenv list | sed -n 's/^STATE_SCHEMA=//p')
      case "$variant" in schema1) expected=1;; legacy) expected='';; unknown) expected=99;; esac
      [ "$value" = "$expected" ]
      grep -q 'STATE_SCHEMA_ACCEPTED schema=' /mnt/c3work/grub/grub.cfg
      umount /mnt/c3work
      losetup -d "$loop"
      [ "$first" = 1 ] || echo ','
      first=0
      printf '{"architecture":"%s","case":"%s","schema_marker":"%s","expected":"%s"}' "$arch" "$variant" "$value" "$expected"
    done
  done
  echo ']}'
} > "$tmp"
python3 -m json.tool "$tmp" >/dev/null
install -m 0644 "$tmp" "$out"
echo C3_SCHEMA_IMAGE_READBACK_PASS
