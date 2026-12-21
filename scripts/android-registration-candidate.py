"""Authenticated base and isolated build locations for the Android installer update."""
from pathlib import Path
import json
import runpy

scripts = Path(__file__).resolve().parent
gate = runpy.run_path(str(scripts/'check-1314-fresh-apps.py'))
release, require, sha = (gate[k] for k in ('release','require','sha'))
bulk = gate['bulk'].parent/'ZunoOS-android-registration-1315-r1'
reports = release['build']/'android-registration-1315-r1'
version = '1.3.15'


def source_info(arch):
    package = gate['package']
    index = package/'release-index.json'
    cms = package/'release-index.cms'
    require(sha(index) == 'd78bf1325eec3d4335776790660cc10c8f3b9f1260f576af4fb71fdb3d1298b6', 'Release index pin')
    require(sha(cms) == 'c336c1df9a1c6f0e82bd879e8d33a7be8f2043fd6068e91626ea7c6e0cfbf366', 'Release CMS pin')
    verifier = gate['common']['r']
    verifier['verify']['check_index_bytes'](verifier['openssl'],index.read_bytes(),cms.read_bytes(),release['trust'],release['enrollment'])
    name = 'inventory/source-inventory.json'
    row, = [x for x in json.loads(index.read_bytes())['artifacts'] if x['path']==name]
    require(sha(package/name) == row['sha256'], 'Signed inventory')
    spec = json.loads((package/name).read_bytes())['architectures'][arch]
    record = json.loads((gate['out']/arch/'mousepad-data.json').read_bytes())['slot_b']
    require(record['prefix_sha256']==spec['root_sha256'], 'Signed 1.3.14 root')
    source = gate['bulk']/arch/'mousepad-update-1-B.qcow2'
    require(source.is_file() and not source.stat().st_mode & 0o222, 'Frozen B')
    return source, record['partition_sha256']
