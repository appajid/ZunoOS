#!/usr/bin/env bash
set -euo pipefail

repo="$PWD"
dest="/Volumes/Macintosh HD2/ZunoOS/releases/C2"
mkdir -p "$dest/docs" "$dest/evidence" "$dest/scripts" "$dest/tests/c2-r1" "$dest/source/installer" "$dest/source/provisioning" "$dest/source/rescue"

cp "$repo/docs/C2-results.txt" "$dest/docs/"
cp "$repo/docs/C1-Paired-Template-Correction-2026-11-23.txt" "$dest/docs/"
cp "$repo/evidence/c2-r1/verified-results.json" "$repo/evidence/c2-r1/image-identity.json" "$dest/evidence/"
for arch in arm64 amd64; do
  cp "$repo/evidence/c2-r1/$arch-corrected-template.json" "$dest/evidence/"
done
cp "$repo/evidence/c2-r1/arm64-media-r5.json" "$repo/evidence/c2-r1/amd64-media-r4.json" "$dest/evidence/"
cp "$repo/evidence/c2-r1/arm64-independent-r5-runtime.json" "$repo/evidence/c2-r1/arm64-export-continuation-r5.json" "$repo/evidence/c2-r1/arm64-normal-r5-runtime.json" "$repo/evidence/c2-r1/arm64-cold-r5-runtime.json" "$dest/evidence/"
cp "$repo/evidence/c2-r1/amd64-independent-r4-runtime.json" "$repo/evidence/c2-r1/amd64-normal-r4-runtime.json" "$repo/evidence/c2-r1/amd64-cold-r4-runtime.json" "$dest/evidence/"
for file in \
  arm64-independent-r5.serial.log arm64-export-continuation-r5.serial.log \
  arm64-normal-r5.serial.log arm64-cold-r5.serial.log \
  amd64-independent-r4.serial.log amd64-normal-r4.serial.log amd64-cold-r4.serial.log \
  arm64-normal-r5-ordinary-note.png arm64-normal-r5-before-power.png arm64-normal-r5-power.png \
  arm64-cold-r5-ordinary-note.png arm64-cold-r5-before-power.png arm64-cold-r5-power.png \
  amd64-normal-r4-ordinary-note.png amd64-normal-r4-before-power.png amd64-normal-r4-power.png \
  amd64-cold-r4-ordinary-note.png amd64-cold-r4-before-power.png amd64-cold-r4-power.png; do
  cp "$repo/evidence/c2-r1/$file" "$dest/evidence/"
done
cp "$repo/scripts/run-c2-independent-r1.py" "$repo/scripts/run-c2-desktop-r1.py" \
  "$repo/scripts/run-c2-export-continuation-r1.py" "$repo/scripts/accept-c2-independent-continuation-r1.py" \
  "$repo/scripts/audit-c2-images-r1.py" "$repo/scripts/verify-c2-r1-results.py" "$dest/scripts/"
cp "$repo/tests/c2-r1/operator-checks.sh" "$dest/tests/c2-r1/"
cp "$repo/installer/src/main.rs" "$dest/source/installer/"
cp "$repo/provisioning/main.cpp" "$dest/source/provisioning/"
cp "$repo/rescue/src/main.rs" "$repo/rescue/Cargo.toml" "$repo/rescue/Cargo.lock" "$dest/source/rescue/"
cat > "$dest/README.txt" <<'EOF'
ZunoOS C2 verified QEMU candidate

Status: independent installation and offline rescue passed on x86-64 and ARM64.
Physical ARM64 remains pending. C2 is an engineering qualification, not Alpha or Beta.

Read docs/C2-results.txt first. Evidence includes the corrected GPT-derived A/B
root audit, serial logs, GUI screenshots and exact media/template hashes.
Corrected templates and standalone rescue media are already stored under:
  /Volumes/Macintosh HD2/ZunoOS/build/c2-r1-arm64/
  /Volumes/Macintosh HD2/ZunoOS/build/c2-r1-amd64/

Credential-bearing work disks, LUKS header backups and synthetic credentials are
intentionally excluded. The private test disks were kept outside this publication.
The historical C1 release was not changed; its paired-template B claim remains
withdrawn and is documented in docs/C1-Paired-Template-Correction-2026-11-23.txt.
Next existing milestone: C3 boot-state recovery. USB and physical hardware were
not modified during C2.
EOF

python3 - "$dest" <<'PY'
import hashlib,json,pathlib,sys
root=pathlib.Path(sys.argv[1])
rows=[]
for p in sorted(x for x in root.rglob('*') if x.is_file() and x.name!='publication-manifest.json'):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
 rows.append({'path':str(p.relative_to(root)),'bytes':p.stat().st_size,'sha256':h.hexdigest()})
manifest={'result':'published and readback verified','files':rows,'excluded':['private test images','LUKS header backups','credentials','USB image']}
(root/'publication-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
check=json.loads((root/'publication-manifest.json').read_text())
assert len(check['files']) >= 30
for row in check['files']:
 p=root/row['path'];h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
 assert p.stat().st_size==row['bytes'] and h.hexdigest()==row['sha256'],row['path']
print('C2_PUBLICATION_READBACK_PASS',len(rows),'files',flush=True)
PY
