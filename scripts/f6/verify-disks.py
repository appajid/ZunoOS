"""Confirm the signed source and separately identify the development image."""
import json, os, runpy, subprocess, sys, tempfile
from pathlib import Path
os.umask(0o077)
build=sys.argv[1]
if not build.isdigit(): raise ValueError('build ID')
scripts=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(scripts))
bulk=Path('/Volumes/Seagate/ZunoOS-f6-r1')
reports=Path('/Volumes/Macintosh HD2/ZunoOS/build/f6-r1')
if not bulk.parent.is_mount() or not reports.parents[2].is_mount(): raise RuntimeError('Storage absent')
tempfile.tempdir=str(bulk)
p=runpy.run_path(str(scripts/'check-1313-pressure.py'))
pins,rel,package,_,_=p['prior']['retry']['rollback']['clean_1316_paths']()
sha,read,require=p['sha'],p['read'],p['require']
index,cms=package/'release-index.json',package/'release-index.cms'
require(sha(index)==pins['index_pin'] and sha(cms)==pins['cms_pin'],'release pins')
r=rel['r']
r['verify']['check_index_bytes'](r['openssl'],index.read_bytes(),cms.read_bytes(),rel['trust'],rel['enrollment'])
inventory=package/'inventory/source-inventory.json'
require(sha(inventory)==read(index)['source_inventory_sha256'],'signed inventory')
spec=read(inventory)['architectures']['arm64']
root=runpy.run_path(str(scripts/'audit-desktop-update-trial.py'))['hash_root']
parent=bulk.parent/'ZunoOS-1316-r1-pressure/arm64/fixture-1.qcow2'
preview=bulk/f'build-{build}/preview.qcow2'
out=reports/f'build-{build}'
artifacts=read(out/'artifacts.json')
for disk in (parent,preview):
    subprocess.run(['qemu-img','check','-q',disk],check=True)
    require(not disk.stat().st_mode&0o222,'immutable')
require(sha(parent)=='59f6ab6cc13102f9620ce78a6221e654092595f1d5e2b7ebdf9341f28670ebff','source')
require(Path(json.loads(subprocess.check_output(['qemu-img','info','--output=json',preview]))['full-backing-filename'])==parent,'parent')
for name,desc in artifacts.items():
    f=preview if name==preview.name else preview.parent/'artifacts'/name
    require(sha(f)==desc['sha256'] and not f.stat().st_mode&0o222,'artifact '+name)
base=root(parent,bulk,spec['root_bytes'])
require(base['prefix_sha256']==spec['root_sha256'] and base==read(reports.parent/'f5-r1/parent-readback.json')['readback'],'signed base mismatch')
pack=artifacts['preview.squashfs']
test=root(preview,bulk,pack['bytes'])
require(test['prefix_sha256']==pack['sha256'] and test['partition_sha256']+'  /dev/vdb5' in (out/'assembly.log').read_text(errors='replace'),'development root')
record=dict(index=sha(index),cms=sha(cms),source=base,source_bytes=spec['root_bytes'],dev=test,dev_bytes=pack['bytes'])
print(record)
(out/'readback.json').write_text(json.dumps(record,indent=2)+'\n')
