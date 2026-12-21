#!/bin/bash
# Read-only FAT evidence audit after the separate failure-capture QEMU run.
set -euo pipefail
arch=$1
case "$arch" in arm64|amd64);;*)exit 64;;esac
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
out="$repo/build/desktop-diag7-rebuilt-20261114-$arch"
disk="$out/diagnostics-evidence-audit.img"
[ -f "$disk" ] && [ ! -L "$disk" ]
L=$(losetup --find --show --partscan --read-only "$disk");part=$L
root=$(mktemp -d)
cleanup(){ mountpoint -q "$root" && umount "$root" || :;losetup -d "$L";rmdir "$root";}
trap cleanup EXIT
fsck.vfat -n "$part"
mount -o ro "$part" "$root"
python3 - "$root" "$repo" "$arch" <<'ENDPY'
from pathlib import Path
import sys,json,shutil,hashlib
root,repo,arch=Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3]
logs=list((root/'zunoos-m8').glob('*.log'))
menu=[p for p in logs if p.name.startswith('menu-')]
assert len(menu)==1
text=menu[0].read_text()
assert 'NETWORK_TRANSFER_FAILED curl_exit=7' in text
assert 'Failed to connect to 127.0.0.1 port 9' in text
assert 'POWEROFF_REQUESTED' in text
manual=[p for p in logs if '-manual-' in p.name]
assert manual and all('M8_DIAGNOSTIC_END' in p.read_text() for p in manual)
out=repo/'evidence/rebuild-20261114'/f'{arch}-diagnostic-saved-logs';out.mkdir(exist_ok=True)
for p in logs:shutil.copyfile(p,out/p.name)
result={'result':'verified','arch':arch,'curl_exit':7,'automatic_failure_state_saved':True,'clean_poweroff_recorded':True,'log_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in logs},'scope':'Offline QEMU failure capture; no physical Wi-Fi or suspend claim'}
(repo/'evidence/rebuild-20261114'/f'{arch}-diagnostics-audit.json').write_text(json.dumps(result,indent=2)+'\n')
print('REBUILT_FAILURE_EVIDENCE_AUDIT_PASS',arch)
ENDPY
