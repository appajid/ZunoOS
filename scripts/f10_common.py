"""F10 uses F9's post-recovery cold boot and the unchanged F8 signed update."""
import json,os,runpy,subprocess,tempfile
from pathlib import Path
scripts=Path(__file__).resolve().parent
base=runpy.run_path(str(scripts/'f9-arm.py'))
need,read,sha,save,frozen,ordered,support,rescue,prior=(base[n] for n in
    ('need','read','sha','save','frozen','ordered','support','rescue','prior'))
bulk=base['bulk'].parent/'ZunoOS-f10-r1'
hd=base['hd'].parent/'f10-r1'
need(not bulk.is_symlink() and not hd.is_symlink(),'F10 output paths')
logs=hd/'arm64'
disks=bulk/'arm64'
recovered=base['disks']/'cold.qcow2'
media=base['old']/'media'
proof=read(prior/'signed-bundle-verification.json')
source=read(base['logs']/'source.json')
expected=read(prior/'signed-1/arm64/baseline/result.json')
roots=read(prior/'signed-1/arm64/roots.json')
tempfile.tempdir=str(bulk)
def check_inputs():
    for folder,inventory,pin in [(base['hd'],'SHA256SUMS','2b482926f3db059317c7c55ca02ba6239398ad9ff1330ad342f35eb6bdbcbe0f'),
            (prior,'signed-1/SHA256SUMS','322ee20c5c467d820bf576d091461d1ec775758dd91317ecdceaf7b40572670c')]:
        need(sha(folder/inventory)==pin,'prior inventory')
        subprocess.run(['shasum','-a','256','--quiet','-c',inventory],cwd=folder,check=True)
    frozen(recovered,read(base['logs']/'cold/result.json')['disk'])
    ordered((base['logs']/'fallback/boot.log').read_text(errors='replace'),['HEALTH_FAILED slot=A version=1.3.17','reboot: Restarting system','HEALTHY slot=B version=1.3.16'])
    need('F9_ORIGINAL_GRUB_RESTORED_SELECTION_UNCHANGED' in (base['logs']/'clean.log').read_text(errors='replace'),'fault removed')
    for label,parent in [('cold','clean'),('clean','fallback'),('fallback','trial'),('trial',None)]:
        path=base['disks']/(label+'.qcow2')
        backing=base['disks']/(parent+'.qcow2') if parent else base['stage']
        pin=source['trial'] if label=='trial' else read(base['logs']/'clean.json')['clean'] if label=='clean' else read(base['logs']/label/'result.json')['disk']
        need(base['disk_check'](path,backing)==pin,'recovery ancestry '+label)
    frozen(base['stage'],source['staged'])
    need(proof==source['signed'] and [f.name for f in media.iterdir() if not f.name.startswith('.')]==['managed-alpha.raucb'],'signed packet')
    bundle=media/'managed-alpha.raucb'
    frozen(bundle,proof['bundle_sha256'])
    api=runpy.run_path(str(scripts/'f8-kit.py'))
    trust=api['trust']()
    cms=prior/'public-signatures/arm64-update.cms'
    manifest=prior/'Offline-Signing/arm64-update-manifest.raucm'
    with bundle.open('rb') as stream:
        stream.seek(-8,2)
        size=int.from_bytes(stream.read(8),'big')
        need(0<size<=65536,'footer size')
        stream.seek(-8-size,2)
        need(stream.read(size)==cms.read_bytes(),'embedded CMS')
    decoded=subprocess.check_output([api['ssl'],'cms','-verify','-binary','-inform','DER','-purpose','any','-x509_strict','-nointern','-no-CApath','-no-CAstore','-CAfile',trust/'ca.pem','-certfile',trust/'leaf.pem','-in',cms])
    need(sha(cms)==proof['cms_sha256'] and decoded==manifest.read_bytes() and sha(manifest)==proof['manifest_sha256']==api['expected'],'signed manifest')
    need(b'version=1.3.17' in decoded.splitlines() and ('sha256='+roots['A']['prefix_sha256']).encode() in decoded.splitlines(),'target root')
    save(logs/'source.json',dict(parent=str(recovered),disk=sha(recovered),bundle=proof,roots=roots))
    print('Recovered F9 original boot chain and signed F8 update verified',flush=True)
def disk_check(child,parent,updating=False):
    if not updating:return base['disk_check'](child,parent)
    subprocess.run(['qemu-img','check','-q',child],check=True)
    info=json.loads(subprocess.check_output(['qemu-img','info','--output=json',child]))
    need(not child.stat().st_mode&0o222 and Path(info['full-backing-filename'])==parent and not info.get('snapshots'),'picker disk')
    b=roots['B']
    for part in json.loads(subprocess.check_output(['qemu-img','map','--output=json',child])):
        need(part['depth'] or part['start']>=b['offset']+b['bytes'] or part['start']+part['length']<=b['offset'],'unexpected writes to B')
    return sha(child)
if __name__=='__main__':
    for d in (disks,logs):d.mkdir(parents=True)
    check_inputs()
