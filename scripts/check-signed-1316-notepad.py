"""1.3.15 A to signed 1.3.16 B, then operator rollback to A, without reinstalling Notepad."""
import argparse
import configparser
import json
import os
from pathlib import Path
import runpy
import subprocess

scripts = Path(__file__).resolve().parent
candidate = runpy.run_path(str(scripts/'android-installer-candidate.py'))
prior = runpy.run_path(str(scripts/'check-1315-startup.py'))
gate,bulk,work,sha,require = (candidate[k] for k in ('gate','bulk','reports','sha','require'))
retention = gate['retention']
desktop = gate['qa']['desktop']
picker = runpy.run_path(str(scripts/'check-signed-1313-backups.py'))
hash_root = runpy.run_path(str(scripts/'audit-desktop-update-trial.py'))['hash_root']
disks,logs = bulk/'signed-tests',work/'signed-tests'
pin = 'fcec7b96b113863eb5da05b8a99dd4a7322756d853ca95c3197958485122e101'
packet = work/'Offline-Signing/signing-request.json'


def read(path):
    return json.loads(path.read_bytes())


def write(path,data):
    with path.open('x') as f:
        json.dump(data,f,indent=2)
        f.write('\n')


def config(path):
    spec=configparser.ConfigParser()
    spec.read(path)
    return spec


def establish(arch):
    os.umask(0o077)
    _, digest = candidate['source_info'](arch)
    require(sha(packet)==pin and sha(work/'Evidence-SHA256SUMS')==
            '68d2e4a3094e9fa46a9f6d308ef19a7e5fbf8519fc1ed4c86d3bdf859f3ba76e','Reviewed candidate')
    require((work/'artifacts').resolve(strict=True)==bulk,'Seagate')
    for root in (work,prior['logs']):
        subprocess.run(['shasum','-a','256','--quiet','-c','Evidence-SHA256SUMS'],cwd=root,check=True)
    for root in (logs,disks):
        (root/arch).mkdir(parents=True,exist_ok=True)
    media=bulk/arch/'media'
    media.mkdir(exist_ok=True)
    link=work/arch/'media'
    if not link.is_symlink():
        link.symlink_to(media)
    require(link.resolve(strict=True)==media,'Seagate update folder')
    signed=prior['logs']/arch/'signed-2'
    previous=read(signed/'verified.json')
    note = 'maple river '+('east' if arch=='arm64' else 'west')
    manifest=prior['work']/arch/'update-manifest.raucm'
    size=config(manifest).getint('image.rootfs','size')
    source=prior['disks']/arch/'signed-2.qcow2'
    require(not source.stat().st_mode & 0o222 and previous['manifest']==sha(manifest)
            and previous['note']==note,'Signed source')
    trust=scripts.parent/'build/a33-managed-alpha-r1/public/update'
    ssl='/opt/homebrew/opt/openssl@3/bin/openssl'
    subprocess.run([ssl,'verify','-x509_strict','-check_ss_sig','-crl_check','-trusted',trust/'ca.pem',
                    '-CRLfile',trust/'crl.pem',trust/'leaf.pem'],check=True)
    cms=prior['work']/'public-signatures'/(arch+'-update.cms')
    decoded=subprocess.check_output([ssl,'cms','-verify','-binary','-inform','DER','-purpose','any',
             '-x509_strict','-nointern','-no-CApath','-no-CAstore','-CAfile',trust/'ca.pem',
             '-certfile',trust/'leaf.pem','-in',cms])
    require(decoded==manifest.read_bytes(),'Prior CMS')
    root=hash_root(source,disks/arch,size,'A')
    require(root==previous['root'] and root['partition_sha256']==digest,'Source A')
    print(arch,'1.3.15 signed A root verified',flush=True)
    desktop['exercise'](arch,'notepad','baseline',str(source.with_suffix('')),'reboot',
        location=(disks,logs),expected_slot='A',expected_version='1.3.15',screenshot_dir=disks/arch,
        workflow=app_workflow(note))
    out=logs/arch/'baseline'
    trace=(out/'boot.log').read_text(errors='replace')
    require(trace.count('GRUB_SELECT')==1 and 'HEALTHY slot=A version=1.3.15' in trace and
            'reboot: Power down' in trace and 'ZUNO_ANDROID_TABLET' in trace and 'ZUNO_APK_LAUNCHED' in trace
            and not any(m in trace for m in ('task=install','Kernel panic','Oops:','deadline reached','HEALTH_FAILED')),
            'Clean baseline')
    retention['visible'](out/'opened.png',note,(345,120,997,235))
    prior['retry']['check_parent'](disks/arch/'baseline.qcow2',source)
    write(logs/arch/'baseline.json',dict(arch=arch,slot='A',version='1.3.15',source=str(source),
          note=note,root=root,opened=sha(out/'opened.png'),prior_manifest=sha(manifest),prior_cms=sha(cms)))
    print(arch,'1.3.15 baseline note passed',flush=True)



def app_workflow(note):
    def reopen(ui):
        desktop['move'](ui.q,360,340)
        for marker in ('ZUNO_M8 INPUT_KEYMAP','ZUNO_INPUT_REPLY ok=1','ZUNO_M8 DRAW'):
            ui.guest.wait(marker,timeout=30)
        retention['app_workflow'](note)(ui)
    return reopen


def check_proof(arch):
    proof=read(work/'signed-bundle-verification.json')
    require(sha(packet)==proof['request_sha256']==pin,'1.3.16 signing request')
    proof=proof['architectures'][arch]
    manifest=work/arch/'update-manifest.raucm'
    cfg=config(manifest)
    require(cfg['update']['version']=='1.3.16' and cfg['update']['compatible']==f'zunoos-managed-alpha-{arch}-update',
            '1.3.16 identity')
    require(proof['manifest_sha256']==sha(manifest)==read(packet)['inputs'][arch+'-update-manifest.raucm'],
            'Authenticated manifest')
    require(proof['cms_sha256']==sha(work/'public-signatures'/(arch+'-update.cms')),'Authenticated CMS')
    return proof


def test(arch, phase):
    os.umask(0o077)
    proof=check_proof(arch)
    folder, out = disks/arch,logs/arch
    base=read(out/'baseline.json')
    note=base['note']
    source=folder/'baseline.qcow2'
    prior['retry']['check_parent'](source,Path(base['source']))
    media=gate['package']/'media'/arch
    if phase in ('select-A','audit'):
        candidate['source_info'](arch)
        row,=[r for r in read(gate['package']/'release-index.json')['artifacts']
              if r['path']==f'media/{arch}/managed-alpha-rescue.img']
        require(sha(media/'managed-alpha-rescue.img')==row['sha256'],'Authenticated rescue')
    if phase=='select-A':
        keys=read(scripts.parent/'config/c2-credentials.local.json')[arch]
        retention['control'](arch,folder/'updated.qcow2',folder/'select-A.qcow2',out/phase,'B',{},keys,
                             package_media=media,running_version='1.3.16',rollback_to='A')
    elif phase=='audit':
        audit=runpy.run_path(str(scripts/'audit-1314-fresh-apps.py'))
        points={'seed':source,'staged':folder/'install.qcow2',
                'updated':folder/'updated.qcow2','restored':folder/'restored.qcow2'}
        records=audit['inspect_checkpoints'](arch,'notepad',out,folder,points)
        original=read(prior['retry']['logs']/arch/'note-records.json')['cold']
        require(original['note']==note and all(x==original for x in records.values()),'Original SQLite rows')
        write(out/'note-records.json',records)
    elif phase=='roots':
        final=folder/'restored.qcow2'
        size=config(prior['work']/arch/'update-manifest.raucm').getint('image.rootfs','size')
        cfg=config(work/arch/'update-manifest.raucm')
        a=hash_root(final,folder,size,'A')
        b=hash_root(final,folder,cfg.getint('image.rootfs','size'),'B')
        require(a==base['root'] and b['prefix_sha256']==cfg['image.rootfs']['sha256'],'Signed slots after rollback')
        write(out/'roots.json',dict(A=a,B=b))
    else:
        parent,slot,version={'install':('baseline','A','1.3.15'),'updated':('install','B','1.3.16'),
                             'restored':('select-A','A','1.3.15')}[phase]
        installing=phase=='install'
        def install(ui):
            picker['identity'](ui,version,slot)
            picker['install_from_picker'](ui,proof)
        updates=(work/arch/'media').resolve(strict=True)
        if installing:
            require(updates==bulk/arch/'media' and sha(updates/'managed-alpha.raucb')==proof['bundle_sha256'],
                    'Signed media readback')
        desktop['exercise'](arch,'desktop' if installing else 'notepad',phase,parent,'reboot',
            location=(disks,logs),expected_slot=slot,expected_version=version,screenshot_dir=folder,
            workflow=install if installing else app_workflow(note),update_folder=updates if installing else None)
        trace=(out/phase/'boot.log').read_text(errors='replace')
        require(trace.count('GRUB_SELECT')==1 and 'reboot: Power down' in trace and
                not any(m in trace for m in ('Kernel panic','Oops:','deadline reached','HEALTH_FAILED')),
                'Uninterrupted boot')
        if not installing:
            require('ZUNO_APK_LAUNCHED' in trace and 'ZUNO_ANDROID_TABLET' in trace and
                    'ZUNO_APK_START task=install' not in trace,'Tablet launch without reinstall')
            retention['visible'](out/phase/'opened.png',note,(345,120,997,235))
    print(arch,phase,'passed',flush=True)


if __name__=='__main__':
    phases=('install','updated','select-A','restored','roots','audit')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arch',choices=['amd64','arm64'])
    parser.add_argument('phase',choices=('baseline','signed',*phases),default='baseline',nargs='?')
    args=parser.parse_args()
    if args.phase=='baseline':
        establish(args.arch)
    else:
        for phase in phases if args.phase=='signed' else [args.phase]:
            test(args.arch,phase)
