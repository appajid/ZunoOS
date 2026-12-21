"""Signed Android update B to A via desktop, operator rollback to B and cold note readback."""
import argparse
import configparser
import json
import os
from pathlib import Path
import runpy
import subprocess

scripts = Path(__file__).resolve().parent
candidate = runpy.run_path(str(scripts/'android-registration-candidate.py'))
gate,bulk,work,sha,require = (candidate[k] for k in ('gate','bulk','reports','sha','require'))
previous = runpy.run_path(str(scripts/'check-1314-apk-registration.py'))
picker = runpy.run_path(str(scripts/'check-signed-1313-backups.py'))
retention = gate['retention']
hash_root = runpy.run_path(str(scripts/'audit-desktop-update-trial.py'))['hash_root']
disks, logs = bulk/'signed-tests', work/'signed-tests'
pin = '7a78e919ec48427d46c4877eccd63b901a282bb37d36410456113bca041c1bda'


def read(path):
    return json.loads(path.read_bytes())


def run(arch, phase):
    directory, out = disks/arch,logs/arch
    for folder in (directory,out):
        folder.mkdir(exist_ok=True,parents=True)
    original = previous['report']/arch
    receipt = read(original/'signed-2.json')
    label = receipt['cold_label']
    source = previous['bulk']/arch/(label+'.qcow2')
    note = 'maple river '+('east' if arch=='arm64' else 'west')
    require(receipt['note']==note and receipt['cold_reopen'] and receipt['version']=='1.3.14'
            and receipt['slot']=='B' and not source.stat().st_mode & 0o222,'Saved 1.3.14 note')
    record=read(work/'signed-bundle-verification.json')
    packet=work/'Offline-Signing/signing-request.json'
    proof=record['architectures'][arch]
    require(record['request_sha256']==sha(packet)==pin,'Signing request')
    require(proof['manifest_sha256']==sha(work/arch/'update-manifest.raucm')
            ==read(packet)['inputs'][arch+'-update-manifest.raucm'],'Update manifest')
    require(proof['cms_sha256']==sha(work/'public-signatures'/(arch+'-update.cms')),'Update signature')
    _,old_hash=candidate['source_info'](arch)
    spec=read(gate['package']/'inventory/source-inventory.json')['architectures'][arch]
    media=gate['package']/'media'/arch
    cfg=configparser.ConfigParser()
    cfg.read(work/arch/'update-manifest.raucm')
    image=cfg['image.rootfs']
    if phase=='baseline':
        retention['visible'](original/label/'opened.png',note,(345,120,997,235))
        trace=(original/label/'boot.log').read_text(errors='replace')
        require('HEALTHY slot=B version=1.3.14' in trace and 'ZUNO_APK_LAUNCHED' in trace and
                'reboot: Power down' in trace, 'Earlier ordinary cold boot')
        require(sha(work/arch/'media/managed-alpha.raucb')==proof['bundle_sha256'],'Bundle readback')
        root=hash_root(source,directory,spec['root_bytes'],'B')
        require(root['prefix_sha256']==spec['root_sha256'] and root['partition_sha256']==old_hash,'Original B')
        (out/'baseline.json').write_text(json.dumps(dict(source=str(source),note=note,root=root,
            opened=sha(original/label/'opened.png'),proof=proof),indent=2)+'\n')
    elif phase=='select-B':
        entry, = [x for x in read(gate['package']/'release-index.json')['artifacts']
                  if x['path']==f'media/{arch}/managed-alpha-rescue.img']
        require(sha(media/'managed-alpha-rescue.img')==entry['sha256'],'Rescue digest')
        keys=read(scripts.parent/'config/c2-credentials.local.json')[arch]
        retention['control'](arch,directory/'updated.qcow2',directory/'select-B.qcow2',out/phase,'A',{},keys,
                             package_media=media,running_version='1.3.15',rollback_to='B')
    elif phase=='audit':
        audit = runpy.run_path(str(scripts/'audit-1314-fresh-apps.py'))
        points = {'seed':source,'staged':directory/'install.qcow2',
                  'updated':directory/'updated.qcow2','restored':directory/'restored.qcow2'}
        rescue, = [x for x in read(gate['package']/'release-index.json')['artifacts']
                   if x['path']==f'media/{arch}/managed-alpha-rescue.img']
        require(sha(media/'managed-alpha-rescue.img')==rescue['sha256'],'Signed rescue')
        records = audit['inspect_checkpoints'](arch,'notepad',out,directory,points)
        require(all(x['note']==note and any(t=='NoteContents' and row[1]==note
                    for t,row in x['records']) for x in records.values()),'Exact saved text')
        (out/'note-records.json').write_text(json.dumps(records,indent=2)+'\n')
    elif phase=='roots':
        final=directory/'restored.qcow2'
        a=hash_root(final,directory,int(image['size']),'A')
        b=hash_root(final,directory,spec['root_bytes'],'B')
        require(a['prefix_sha256']==image['sha256'] and b==read(out/'baseline.json')['root'],'Final slots A and B')
        (out/'roots.json').write_text(json.dumps(dict(A=a,B=b),indent=2)+'\n')
    else:
        parent,version,slot={'install':(str(source.with_suffix('')),'1.3.14','B'),
                             'updated':('install','1.3.15','A'),'restored':('select-B','1.3.14','B')}[phase]
        def install(ui):
            picker['identity'](ui,version,slot)
            picker['install_from_picker'](ui,proof)
        installing=phase=='install'
        require(read(out/'baseline.json')['proof']==proof,'Validated signed bundle')
        gate['qa']['desktop']['exercise'](arch,'desktop' if installing else 'notepad',phase,parent,'reboot',
            location=(disks,logs),expected_slot=slot,expected_version=version,screenshot_dir=directory,
            workflow=install if installing else retention['app_workflow'](note),
            update_folder=(work/arch/'media').resolve(strict=True) if installing else None)
        trace=(out/phase/'boot.log').read_text(errors='replace')
        require(trace.count('ZUNO_M9 GRUB_SELECT')==1 and 'HEALTH_FAILED' not in trace and
                'reboot: Power down' in trace and 'Kernel panic' not in trace,'Uninterrupted boot')
        if not installing:
            require('ZUNO_APK_LAUNCHED' in trace and 'ZUNO_ANDROID_TABLET' in trace and
                    'ZUNO_APK_START task=install' not in trace,'Tablet launch without reinstall')
            retention['visible'](out/phase/'opened.png',note,(345,120,997,235))
    print(arch,phase,'passed',flush=True)


if __name__=='__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    phases = ('baseline','install','updated','select-B','restored','roots','audit')
    parser.add_argument('arch',choices=('amd64','arm64'))
    parser.add_argument('phase',choices=(*phases,'all'))
    args=parser.parse_args()
    for phase in (phases if args.phase=='all' else (args.phase,)):
        run(args.arch,phase)
