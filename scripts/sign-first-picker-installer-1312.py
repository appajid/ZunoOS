"""Prepare the public template-pin packet, or seal and test the returned rescue CMS."""
import argparse
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile

scripts=Path(__file__).resolve().parent
candidate=runpy.run_path(str(scripts/'first-picker-installer-1312.py'))
release=candidate['release']
sha,require,report,bulk,vm=(candidate[k] for k in ('sha','require','report','bulk','vm'))
kit=report/'Offline-Signing'


def packet():
    previous=release['build']/'alpha-1.3.10-admission-r1/Offline-Signing'
    require(sha(previous/'signing-request.json')=='374f739adabbd34d09358dea1b4c3985d24d19d1e44eb018aca96c16fffd2508','Historical signer packet')
    subprocess.run(['shasum','-a','256','--quiet','-c','SHA256SUMS'],cwd=previous,check=True)
    request=json.loads((previous/'signing-request.json').read_bytes())
    request['scope']='Picker-enabled clean installer for signed 1.3.12, QEMU only. New 1.3.10 slot A, original fallback slot B.'
    require(not kit.exists(),'Packet already exists')
    with tempfile.TemporaryDirectory(dir=report) as tmp:
        stage=Path(tmp)/'packet'
        stage.mkdir()
        for arch in release['arches']:
            out=report/arch
            pin=arch+'-rescue-template-pin.txt'
            proof=json.loads((out/'template.json').read_bytes())
            require((out/'rescue-template-pin.txt').read_text()==f"ZUNO_RESCUE_PIN_V1\n{arch} {proof['template_sha256']}\n",'Template identity')
            require('OLD_SIGNATURE_REFUSED' in (out/'prepare.log').read_text(),'Template needs new signature')
            shutil.copyfile(out/'rescue-template-pin.txt',stage/pin)
            request['inputs'][pin]=sha(stage/pin)
        shutil.copy2(previous/'sign-offline.sh',stage/'sign-offline.sh')
        shutil.copyfile(scripts/'sign-managed-alpha-offline.py',stage/'sign-managed-alpha-offline.py')
        shutil.copyfile(release['trust']/'enrollment.txt',stage/'enrollment.txt')
        require(sha(stage/'enrollment.txt')==request['enrollment_manifest_sha256'],'Enrollment')
        (stage/'signing-request.json').write_text(json.dumps(request,indent=2)+'\n')
        (stage/'SHA256SUMS').write_text(''.join(f'{sha(p)}  {p.name}\n' for p in sorted(stage.iterdir())))
        subprocess.run(['shasum','-a','256','--quiet','-c','SHA256SUMS'],cwd=stage,check=True)
        stage.rename(kit)
    print(sha(kit/'signing-request.json'))


def qualify(arch,fingerprint):
    require(sha(kit/'signing-request.json')==fingerprint,'Reviewed request digest')
    req=json.loads((kit/'signing-request.json').read_bytes())
    pin=kit/f'{arch}-rescue-template-pin.txt'
    proof=json.loads((report/arch/'template.json').read_bytes())
    require(req['inputs'][pin.name]==sha(pin) and pin.read_text()==f"ZUNO_RESCUE_PIN_V1\n{arch} {proof['template_sha256']}\n",'Reviewed template pin')
    t=release['trust']/'rescue'
    certs=['-no-CAstore','-no-CApath','-CAfile',t/'ca.pem']
    subprocess.run([release['openssl'],'verify','-crl_check','-x509_strict',*certs,'-CRLfile',t/'crl.pem',t/'leaf.pem'],check=True)
    cms=report/'public-signatures'/f'{arch}-rescue.cms'
    require(cms.is_file() and 0<cms.stat().st_size<65536,'Missing public rescue CMS')
    sig=cms.read_bytes()
    with tempfile.TemporaryDirectory() as temp:
        tmp=Path(temp)
        transport=tmp/'public.cms'
        transport.write_bytes(sig)
        decoded=subprocess.check_output([release['openssl'],'cms','-verify','-binary','-inform','DER','-in',transport,
            '-content',pin,'-nointern','-certfile',t/'leaf.pem',*certs,'-purpose','any'])
        require(decoded==pin.read_bytes(),'Wrong signed template')
        transport.write_bytes(sig+b'\0'*(-len(sig)%512))
        base=bulk/arch/'installer.qcow2'
        require(sha(base)==proof['installer_overlay_sha256'],'Installer changed')
        published=bulk/'signed-media/media'/arch
        published.mkdir(parents=True)
        image=published/'managed-alpha-rescue.img'
        subprocess.run(['qemu-img','convert','-f','qcow2','-O','raw','-S','4k',base,image],check=True)
        g=vm['Guest'](arch,image,report/arch/'seal.log',tmp,vm['disk_args'](transport,'raw','public-cms',True),prioritize_os_disk=True)
        try:
            vm['prompt'](g)
            vm['check'](g,'test "$(cat /sys/block/vdb/serial)" = public-cms; test "$(findmnt -no SOURCE /)" = /dev/vda3; '
                'blockdev --setrw /dev/vda3; mount -o remount,rw /; '
                f'head -c {len(sig)} /dev/vdb >/etc/zunoos/install-source.pin.cms; '
                'sync; mount -o remount,ro /; zuno-rescue-verify verify-rescue-pin')
            g.shutdown('poweroff -f')
        finally: g.close()
        image.chmod(0o400)
    test_bulk,test_report=bulk/'signed-clean',report/'signed-clean'
    test_bulk.mkdir(exist_ok=True)
    test_report.mkdir(exist_ok=True)
    candidate['clean']['install'](arch,bulk=test_bulk,report=test_report,package=bulk/'signed-media')
    candidate['desktop'](arch,'installed','first-update',location=(test_bulk,test_report))


if __name__=='__main__':
    os.umask(0o077)
    p=argparse.ArgumentParser()
    p.add_argument('phase',choices=('packet','qualify'))
    p.add_argument('--arch',choices=('arm64','amd64'))
    p.add_argument('--request-sha256')
    args=p.parse_args()
    if args.phase=='packet': packet()
    elif args.arch and args.request_sha256: qualify(args.arch,args.request_sha256)
    else: p.error('Qualification requires an architecture and the reviewed request digest')
