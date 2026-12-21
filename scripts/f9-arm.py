"""Authenticate F8 staging, then inject an A-only desktop fault on a new test child."""
from pathlib import Path
import os,sys,json,subprocess,runpy,tempfile,hashlib
os.umask(0o077)
scripts=Path(__file__).resolve().parent
bulk=Path('/Volumes/Seagate/ZunoOS-f9-r1')
hd=Path('/Volumes/Macintosh HD2/ZunoOS/build/f9-r1')
prior=hd.parent/'f8-r1'
old=bulk.parent/'ZunoOS-f8-r1'
logs=hd/'arm64'
disks=bulk/'arm64'
stage=old/'signed-1/arm64/install-update.qcow2'
rescue=old.parent/'ZunoOS-managed-alpha-1.3.16-qemu-r1/media/arm64/managed-alpha-rescue.img'
def need(ok,reason):
    if not ok:raise ValueError(reason)
def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(path):return json.loads(path.read_bytes())
def save(path,data):
    with path.open('x') as f:json.dump(data,f,indent=2)
def ordered(text,items):
    pos=0
    for marker in items:pos=text.index(marker,pos)+len(marker)
need(bulk.parent.is_mount() and hd.parents[2].is_mount() and not bulk.is_symlink() and not hd.is_symlink(),'Storage')
tempfile.tempdir=str(bulk)
trial=runpy.run_path(str(scripts/'test-picker-1312-auto-rollback.py'))
support=trial['support']
def frozen(f,expected):
    need(f.is_file() and not f.is_symlink() and not f.stat().st_mode&0o222 and sha(f)==expected,'Frozen input '+str(f))
def disk_check(path,parent):
    need(not path.stat().st_mode&0o222,'writable child')
    subprocess.run(['qemu-img','check','-q',path],check=True)
    info=json.loads(subprocess.check_output(['qemu-img','info','--output=json',path]))
    need(Path(info['full-backing-filename'])==parent and not info.get('snapshots'),'chain')
    slots=read(prior/'signed-1/arm64/roots.json')
    for block in json.loads(subprocess.check_output(['qemu-img','map','--output=json',path])):
        for root in slots.values():
            need(block['depth'] or block['start']>=root['offset']+root['bytes'] or block['start']+block['length']<=root['offset'],'slot writes')
    return sha(path)
def arm():
    disks.mkdir(parents=True)
    logs.mkdir(parents=True)
    evidence=prior/'signed-1/SHA256SUMS'
    need(sha(evidence)=='322ee20c5c467d820bf576d091461d1ec775758dd91317ecdceaf7b40572670c','F8 pin')
    subprocess.run(['shasum','-a','256','--quiet','-c',evidence],cwd=prior,check=True)
    api=runpy.run_path(str(scripts/'f8-kit.py'))
    trust=api['trust']()
    manifest=prior/'Offline-Signing/arm64-update-manifest.raucm'
    proof=read(prior/'signed-bundle-verification.json')
    cms=prior/'public-signatures/arm64-update.cms'
    verified=subprocess.check_output([api['ssl'],'cms','-verify','-binary','-inform','DER','-purpose','any','-x509_strict','-nointern','-no-CApath','-no-CAstore','-CAfile',trust/'ca.pem','-certfile',trust/'leaf.pem','-in',cms])
    need(verified==manifest.read_bytes() and sha(manifest)==proof['manifest_sha256']==api['expected'] and sha(cms)==proof['cms_sha256'],'signed CMS')
    folder=prior/'signed-1/arm64/install-update'
    trace=(folder/'boot.log').read_text(errors='replace')
    ordered(trace,['HEALTHY slot=B version=1.3.16','ZUNO_UPDATE_UI SUBMITTED','ZUNO_TRUST VERIFIED manifest_sha256='+sha(manifest)+' payload_verity=1','INSTALL_WORKER_COMPLETE verified_exit=0','STAGE_COMPLETE inactive_ready=1 reboot_required=1','ZUNO_UPDATE_UI READY','reboot: Power down'])
    frozen(stage,read(folder/'result.json')['disk'])
    frozen(old/'media/managed-alpha.raucb',proof['bundle_sha256'])
    print('F8 signature, bundle, staging and disk verified')
    record=read(prior/'build-1/audit-1/verified.json')
    frozen(rescue,record['rescue'])
    print('Rescue verified')
    child=disks/'trial.qcow2'
    trial['arm_trial']('arm64',stage,child,logs,rescue,slot='A')
    fixture=(logs/'fixture.log').read_text(errors='replace')
    need('SIGNED_A_TRIAL_SESSION_FAULT_ARMED' in fixture and 'STEP_RC=0' in fixture,'trial fault')
    trial_hash=disk_check(child,stage)
    save(logs/'source.json',dict(f8=sha(evidence),staged=read(folder/'result.json')['disk'],rescue=record['rescue'],signed=proof,trial=trial_hash))
    print('A only session fault ready',trial_hash)
if __name__=='__main__':arm()
