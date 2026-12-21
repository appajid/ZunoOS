"""Freeze the tested two-architecture storage rescue and 1.3.11 update pair for offline review."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile

scripts=Path(__file__).resolve().parent
build=(scripts.parent/'build').resolve()
evidence=build/'managed-alpha-1311-index-r1'
package=Path('/Volumes/Seagate/ZunoOS-managed-alpha-1.3.11-qemu-r1')
storage=build/'storage-profiles-r1'
updates=build/'fresh-retention-ab-r1'
recovery=build/'fresh-recovery-1311-r1'
trust=build.parent/'releases/A3.3-alpha-production-enrollment-r1/public-enrollment'
enrollment='189ee654bab36148aa6c57502290cc6ce54235b9250d795d1ad2dd3be06b76f5'
arches=('amd64','arm64')
support=runpy.run_path(str(scripts/'storage-profile-rescue.py'))
sha=support['sha']


def require(ok,detail):
    if not ok:
        raise ValueError(str(detail))


def read(p):
    return json.loads(p.read_bytes())


def write_json(path,doc):
    with path.open('x') as f:
        json.dump(doc,f,indent=2)
        f.write('\n')


def media(arch):
    evidence.mkdir(exist_ok=True)
    dest=package/'media'/arch
    dest.mkdir(parents=True)
    stage=read(storage/f'{arch}-stage-r2/receipt.json')
    overlay=Path(stage['media'])
    require(sha(overlay)==stage['media_sha256'],overlay)
    chain=json.loads(subprocess.check_output(['qemu-img','info','--backing-chain','--output=json',overlay]))
    require(len(chain)==2 and chain[1]['format']=='raw' and chain[0]['format']=='qcow2',overlay)
    base=Path(chain[1]['filename'])
    require(not any(p.stat().st_mode & 0o222 for p in (base,overlay)) and sha(base)==stage['base_sha256'],base)
    raw=dest/'managed-alpha-rescue.img'
    bundle=dest/'managed-alpha-update.raucb'
    proof=read(recovery/'Verified-inputs.json')['architectures'][arch]
    require(proof==read(updates/'signed-bundle-verification.json')['architectures'][arch],arch)
    with tempfile.TemporaryDirectory(dir=dest) as tmp:
        w=Path(tmp)
        flat=w/'rescue.img'
        subprocess.run(['qemu-img','convert','-f','qcow2','-O','raw','-S','4k',overlay,flat],check=True)
        subprocess.run(['qemu-img','compare','-f','qcow2','-F','raw',overlay,flat],check=True)
        require(flat.stat().st_size==chain[0]['virtual-size'],flat)
        flat.chmod(0o400)
        flat.rename(raw)
        shutil.copyfile(updates/arch/'media/managed-alpha.raucb',w/'update')
        require(sha(w/'update')==proof['bundle_sha256'],bundle)
        (w/'update').chmod(0o400)
        (w/'update').rename(bundle)
        q=support['Guest'](arch,raw,evidence/(arch+'-rescue-boot.log'),w,readonly=True,
                           image_format='raw',prioritize_os_disk=True)
        try:
            support['prompt'](q)
            cmd='test "$(blockdev --getro /dev/vda)" = 1; cd /usr/bin; '
            for line in stage['tools'].splitlines():
                digest,name=line.split()
                require(name in ('zuno-rescue','zuno-provision-core','zuno-install'),name)
                cmd+=f'echo "{digest}  {name}" | sha256sum -c; '
            support['check'](q,cmd+'/usr/bin/zuno-rescue-verify verify-rescue-pin; echo STANDALONE_RESCUE_CHECK_PASSED',180)
            q.shutdown('poweroff -f')
        finally:
            q.close()
    write_json(evidence/(arch+'-media.json'),dict(arch=arch,source_overlay_sha256=stage['media_sha256'],
        source_base_sha256=stage['base_sha256'],compared_all_sectors=True,rescue_sha256=sha(raw),
        update_sha256=proof['bundle_sha256'],tools=stage['tools'].splitlines(),log_sha256=sha(evidence/(arch+'-rescue-boot.log'))))


def freeze():
    require(sha(trust/'enrollment.txt')==enrollment,trust)
    for folder,name in [(storage,'Evidence-SHA256SUMS'),(updates,'Retention-SHA256SUMS'),(recovery,'Recovery-SHA256SUMS')]:
        subprocess.run(['shasum','-a','256','--quiet','-c',name],cwd=folder,check=True)
    require(not (package/'release-index.json').exists(),'Package already frozen')
    for d in ['inventory','docs','evidence']:
        (package/d).mkdir(exist_ok=True)
    for source in [storage/'Storage-profile-results.txt',updates/'Fresh-retention-results.txt',recovery/'Recovery-results.txt']:
        shutil.copyfile(source,package/'evidence'/source.name)
    shutil.copyfile(scripts.parent/'rescue/operator.txt',package/'docs/Rescue-operator.txt')
    src=Path('/Volumes/Seagate/ZunoOS-storage-profiles-r1/build-r1/source')
    guide=sha(package/'docs/Rescue-operator.txt')
    # The final media staging step installs the updated operator guide separately from the compiler snapshot.
    for arch in arches:
        with tempfile.TemporaryDirectory() as tmp:
            g=support['Guest'](arch,package/'media'/arch/'managed-alpha-rescue.img',
                evidence/(arch+'-operator-guide.log'),Path(tmp),readonly=True,image_format='raw',prioritize_os_disk=True)
            try:
                support['prompt'](g)
                support['check'](g,f'echo "{guide}  /usr/share/zunoos/rescue-operator.txt" | sha256sum -c; '
                    'grep -q -- --desktop-storage /usr/share/zunoos/rescue-operator.txt')
                g.shutdown('poweroff -f')
            finally:
                g.close()
    inventory=dict(base_version='1.3.10',signed_update='1.3.11',scope='Internal Managed Alpha for QEMU',
                   installed_operator_guide_sha256=guide,compiler_snapshot_files={str(p.relative_to(src)):sha(p) for p in sorted(src.rglob('*')) if p.is_file()},
                   revised_utilities={},production_update_inputs=read(recovery/'Verified-inputs.json')['architectures'])
    media_roles={}
    for arch in arches:
        proof=read(evidence/(arch+'-media.json'))
        inventory['revised_utilities'][arch]=proof
        for suffix,kind,digest in [('rescue.img','rescue-image',proof['rescue_sha256']),('update.raucb','rauc-verity-update',proof['update_sha256'])]:
            name=f'media/{arch}/managed-alpha-{suffix}'
            media_roles[name]=(arch,kind,digest)
    write_json(package/'inventory/source-inventory.json',inventory)
    rows=[]
    for p in sorted(package.rglob('*')):
        if p.is_dir():
            continue
        require(p.is_file() and not p.is_symlink(),p)
        name=p.relative_to(package).as_posix()
        digest=sha(p)
        arch,kind,expected=media_roles.get(name,('all','support',digest))
        require(expected==digest,p)
        rows.append(dict(path=name,arch=arch,kind=kind,bytes=p.stat().st_size,sha256=digest))
    require(len(rows)==9,len(rows))
    index=package/'release-index.json'
    write_json(index,dict(schema=1,candidate='managed-alpha-1-3-11-qemu-storage-r1',channel='managed-alpha',
        version='1.3.11',track='qemu-alpha',enrollment_sha256=enrollment,
        source_inventory_sha256=sha(package/'inventory/source-inventory.json'),artifacts=rows))
    projection={r['path']:r['sha256'] for r in rows}
    projection['release-index.json']=sha(index)
    (package/'SHA256SUMS').write_text(''.join(f'{h}  {n}\n' for n,h in sorted(projection.items())))
    for p in package.rglob('*'):
        if p.is_file():p.chmod(0o400)
    print(sha(index),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=[*arches,'freeze'])
    action=p.parse_args().action
    if action=='freeze':freeze()
    else:media(action)
