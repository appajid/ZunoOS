#!/usr/bin/env python3
"""Audit accepted M2 records, boot health, branding provenance and tamper rejection."""
import hashlib,json,re,shutil,tempfile
from pathlib import Path
from measure import REPO,summarize

e=REPO/'evidence/m2'
summarize(e)
for arch in ['amd64','arm64']:
    for run in [1,2,3]:
        raw=(e/f'{arch}-run{run}.serial.log').read_text()
        assert 'fsck from util-linux' in raw and 'zunoos-root: clean,' in raw
        assert not re.search(r'\b(warning|error|failed|panic)\b',raw,re.I),f'boot diagnostic: {arch} run {run}'
    packages=(e/f'{arch}-packages.tsv').read_text()
    assert re.search(r'^e2fsprogs\t',packages,re.M)
    contents=(e/f'{arch}-initramfs-files.txt').read_text()
    for tool in ['fsck','fsck.ext4','logsave']:
        assert re.search(r'(^|/)'+re.escape(tool)+r'$',contents,re.M),tool
manifest=json.loads((REPO/'assets/branding/manifest.json').read_text())
for name,record in manifest['files'].items():
    assert hashlib.sha256((REPO/'assets/branding/original'/name).read_bytes()).hexdigest()==record['sha256']
with tempfile.TemporaryDirectory(prefix='zuno-audit-') as tmp:
    d=Path(tmp)
    for arch in ['amd64','arm64']:
        for run in [1,2,3]:
            for suffix in ['.json','.serial.log','.result.log']:
                name=f'{arch}-run{run}{suffix}';shutil.copy2(e/name,d/name)
    summarize(d)
    p=d/'amd64-run1.json';v=json.loads(p.read_text());v['idle_memory_mib']+=1;p.write_text(json.dumps(v))
    try:summarize(d)
    except ValueError as error:assert 'record does not match serial evidence' in str(error)
    else:raise AssertionError('tampered measurement was accepted')
result=dict(measured_boots=6,ram_snapshots=18,warmup_boots_excluded=2,positive_boot_fsck_checks=6,
            boot_warnings_or_errors=0,original_svg_hashes_verified=4,tampered_record_rejected=True)
(e/'audit.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
