#!/bin/sh
set -eu
for a in arm64 amd64;do
 d=$(mktemp -d)
 unsquashfs -no-progress -d "$d/units" "build/m12-k734r2-$a/root-v1.squashfs" etc/systemd/system usr/lib/systemd/system > /dev/null
 python3 - "$a" "$d/units" <<'PY'
from pathlib import Path
import sys,json
arch=sys.argv[1];root=Path(sys.argv[2]);rows=[]
for p in root.rglob('*'):
 if p.is_file() and not p.is_symlink() and p.suffix in ['.service','.conf','.socket','.mount']:
  for n,line in enumerate(p.read_text(errors='replace').splitlines(),1):
   if line.startswith('RestrictFileSystems=') and line.split('=',1)[1].strip():rows.append({'file':str(p.relative_to(root)),'line':n,'directive':line})
cfg=Path(f'build/kernel-7.3.4-{arch}/config').read_text()
r={'configured_restrict_filesystems':rows,'btf_enabled':'CONFIG_DEBUG_INFO_BTF=y' in cfg,'scope':'Small custom kernel omits BTF. systemd optional BPF filesystem-filter probe is not qualified; existing namespace/path protections are separate. No general BPF filesystem-policy support claim.'}
Path(f'evidence/m12-k734r2/{arch}-bpf-filesystem-policy.json').write_text(json.dumps(r,indent=2)+'\n');print(arch,json.dumps(r))
PY
 rm -rf "$d"
done
