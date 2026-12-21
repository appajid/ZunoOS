"""1.3.16. Use the clean profile with the same B root as the signed 1.3.15 A readback."""
import configparser
import json
from pathlib import Path
import runpy

scripts=Path(__file__).resolve().parent
prev=runpy.run_path(str(scripts/'android-registration-candidate.py'))
gate,release,require,sha=(prev[k] for k in ('gate','release','require','sha'))
bulk=prev['bulk'].parent/'ZunoOS-android-installer-1316-r1'
reports=prev['reports'].parent/'android-installer-1316-r1'
version='1.3.16'
wait_for_input=True
helper_sha='ea9fe28ce93fb6d41b189a4ae3f67496695c58d82a6dcb930221d6e5a0925b40'


def source_info(arch):
    prev['source_info'](arch)  # Also authenticates the original rescue index.
    root=prev['reports']
    require(bulk.parent.resolve()==Path('/Volumes/Seagate') and
            reports.parent.resolve()==Path('/Volumes/Macintosh HD2/ZunoOS/build'),'Storage roots')
    manifest=root/arch/'update-manifest.raucm'
    request=root/'Offline-Signing/signing-request.json'
    require(sha(request)=='7a78e919ec48427d46c4877eccd63b901a282bb37d36410456113bca041c1bda'
            and sha(manifest)==json.loads(request.read_bytes())['inputs'][arch+'-update-manifest.raucm'],'1.3.15 input')
    cfg=configparser.ConfigParser()
    cfg.read(manifest)
    evidence=root/'startup-reliability-r1'
    require(sha(evidence/'Evidence-SHA256SUMS')=='63e236630675b905ecbc84d753834a61405cdecdaf77aff578c9de8fba1e2d8c','Source evidence')
    def record(name):
        path=evidence/arch/name
        require(f'{sha(path)}  {arch}/{name}' in (evidence/'Evidence-SHA256SUMS').read_text().splitlines(),'Source readback')
        return json.loads(path.read_bytes())
    signed=record('signed-2/verified.json')
    clean=record('baseline.json' if arch=='amd64' else 'native-1.json')
    require(signed['manifest']==sha(manifest) and signed['root']['prefix_sha256']==cfg['image.rootfs']['sha256']
            and signed['root']['partition_sha256']==clean['root']['partition_sha256'],'Previous signed root')
    require(sha(scripts.parent/'config/app-profiles/android-app')==helper_sha
            and record('reply-1.json')['note']==signed['note'],'Tested installer')
    parent=prev['bulk']/arch/'assemble/preview.qcow2'
    require(parent.is_file() and not parent.stat().st_mode & 0o222,'Frozen B source')
    return parent,signed['root']['partition_sha256']
