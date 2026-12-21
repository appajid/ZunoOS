#!/usr/bin/env python3
"""Materialize a stopped overlay using isolated APFS clones, then compare every virtual byte."""
import argparse,subprocess,json
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('arch',choices=['arm64','amd64']);p.add_argument('source');p.add_argument('tag');a=p.parse_args();import re;assert re.fullmatch('[a-z0-9-]+',a.source) and re.fullmatch('[a-z0-9-]+',a.tag)
repo=Path(__file__).resolve().parents[1];d=(repo/f'build/m11-candidate-r6-{a.arch}').resolve();assert d==Path(f'/Volumes/Macintosh HD2/ZunoOS/build/m11-candidate-r6-{a.arch}')
base=d/('rootfs.ext4' if a.arch=='arm64' else 'zunoos-m8-thinkpad-bios.img');source=d/f'{a.source}.qcow2';audit=d/f'{a.tag}-audit.img';delta=d/f'{a.tag}-audit-export-delta.qcow2'
assert base.is_file() and source.is_file() and not base.is_symlink() and not source.is_symlink()
for target in [audit,delta]:assert not target.exists() and not target.is_symlink()
base.chmod(0o444)
subprocess.run(['cp','-c',str(base),str(audit)],check=True);audit.chmod(0o644)
subprocess.run(['cp','-c',str(source),str(delta)],check=True)
assert audit.stat().st_ino!=base.stat().st_ino and delta.stat().st_ino!=source.stat().st_ino
subprocess.run(['qemu-img','rebase','-u','-f','qcow2','-F','raw','-b',str(audit),str(delta)],check=True)
info=json.loads(subprocess.check_output(['qemu-img','info','--output=json',str(delta)]));assert Path(info['full-backing-filename'])==audit
subprocess.run(['qemu-img','commit','-f','qcow2',str(delta)],check=True)
comparison=subprocess.run(['qemu-img','compare','-f','qcow2','-F','raw',str(source),str(audit)],check=True,capture_output=True,text=True)
record={'result':'byte-identical stopped workflow materialized','arch':a.arch,'method':'isolated APFS clones; rebase/commit only new delta into new raw clone; full virtual-byte compare','master':str(base),'original_overlay':str(source),'audit':str(audit),'isolated_export_delta':str(delta),'comparison':comparison.stdout.strip()}
(repo/f'evidence/m11/{a.arch}-{a.tag}-audit-export.json').write_text(json.dumps(record,indent=2)+'\n');print(comparison.stdout.strip());print('M11_AUDIT_EXPORT_VERIFIED',a.arch)
