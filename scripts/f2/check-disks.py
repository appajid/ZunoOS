"""Check the frozen source, read slot B and confirm each completed child inherited it."""
from pathlib import Path
import hashlib
import json
import runpy
import subprocess
import sys
import tempfile

s = Path('/Volumes/Seagate/ZunoOS-f2-r1')
old = s.parent/'ZunoOS-fex-wine-r1/arm64'
reports = Path('/Volumes/Macintosh HD2/ZunoOS/build/f2-r1')
if not s.parent.is_mount() or not reports.parents[2].is_mount():
    raise RuntimeError('Missing storage')
tempfile.tempdir = str(s)
scripts = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(scripts))
read_root = runpy.run_path(str(scripts/'audit-desktop-update-trial.py'))['hash_root']
parent = old/'cold2-fixture.qcow2'
ref = json.loads((reports.parent/'fex-wine-r1/arm64/slim1/result.json').read_text())['readback']
record = dict(inputs={},children=[])
for name,pin in [
    ('cold2-fixture.qcow2','bc547a613cfdececaf969f7b1b3c77f5a5a98113ec5e7a00a9f9b5495a77cad6'),
    ('slim1.qcow2','6378db70ec60e81e2297416d099ca206fb4b8555bce0a7bf401a4f6d23628ee0')]:
    disk = old/name
    subprocess.run(['qemu-img','check','-q',disk],check=True)
    with disk.open('rb') as stream:
        digest=hashlib.file_digest(stream,'sha256').hexdigest()
    if digest!=pin or disk.stat().st_mode & 0o222:
        raise RuntimeError(name)
    record['inputs'][name]=digest
config = runpy.run_path(str(scripts/'check-1313-pressure.py'))
pins, rel, package, _, _ = config['prior']['retry']['rollback']['clean_1316_paths']()
index=package/'release-index.json'
inventory=package/'inventory/source-inventory.json'
if config['sha'](index)!=pins['index_pin'] or config['sha'](inventory)!=config['read'](index)['source_inventory_sha256']:
    raise RuntimeError('release inventory')
spec=config['read'](inventory)['architectures']['arm64']
actual = read_root(parent,s,spec['root_bytes'],'B')
if actual['prefix_sha256']!=spec['root_sha256']:
    raise RuntimeError('slot B digest')
record['root_bytes']=spec['root_bytes']
if actual!=ref:
    raise RuntimeError(actual)
record['readback']=actual
for result in sorted((reports/'arm64').glob('*/result.json')):
    disk=s/'arm64'/(result.parent.name+'.qcow2')
    subprocess.run(['qemu-img','check','-q',disk],check=True)
    info=json.loads(subprocess.check_output(['qemu-img','info','--output=json',disk]))
    if disk.stat().st_mode & 0o222 or Path(info['full-backing-filename'])!=parent:
        raise RuntimeError(disk)
    blocks=json.loads(subprocess.check_output(['qemu-img','map','--output=json',disk]))
    if any(b['depth']==0 and b['start']<actual['offset']+actual['bytes'] and
           b['start']+b['length']>actual['offset'] for b in blocks):
        raise RuntimeError('slot B changed in '+str(disk))
    record['children'].append(result.parent.name)
(reports/'parent-readback.json').write_text(json.dumps(record,indent=2)+'\n')
print('Checked slot B',actual,'children',len(record['children']))
