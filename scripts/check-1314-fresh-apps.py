"""Test the optional apps on a fresh signed 1.3.14 desktop, including the A/B transition."""
import argparse
import json
import os
from pathlib import Path
import runpy
import subprocess
import tarfile
import tempfile
import time

from PIL import Image
from test_desktop import chord

scripts = Path(__file__).resolve().parent
release = runpy.run_path(str(scripts / 'package-managed-alpha-1314.py'))
common = release['common']
package = release['package']
bulk = package.parent / 'ZunoOS-1314-r1-fresh-apps'
out = release['evidence'] / 'fresh-apps'
build = release['build']
install = runpy.run_path(str(scripts / 'rehearse-1311-clean-install.py'))
retention = runpy.run_path(str(scripts / 'test-fresh-retention-ab.py'))
qa = retention['qa']
require, sha = release['require'], release['sha']


def provision(arch):
    index = package / 'release-index.json'
    cms = package / 'release-index.cms'
    require(sha(index) == 'd78bf1325eec3d4335776790660cc10c8f3b9f1260f576af4fb71fdb3d1298b6', 'Release index pin')
    require(sha(cms) == 'c336c1df9a1c6f0e82bd879e8d33a7be8f2043fd6068e91626ea7c6e0cfbf366', 'Release CMS pin')
    verifier = common['r']
    verifier['verify']['check_index_bytes'](verifier['openssl'], index.read_bytes(), cms.read_bytes(), release['trust'], release['enrollment'])
    artifacts = json.loads(index.read_bytes())['artifacts']
    for item in artifacts:
        if item['path'].startswith(f'media/{arch}/') or item['path'] == 'inventory/source-inventory.json':
            require(sha(package / item['path']) == item['sha256'], item['path'])
    bulk.mkdir(exist_ok=True)
    out.mkdir(exist_ok=True)
    install['install'](arch, bulk=bulk, report=out, package=package)
    print(arch, 'blank-disk desktop install passed', flush=True)


def add_inputs(arch, *, location=None, source=None, apk_only=False):
    """Copy only the external distributables into Personal, never app state or documents."""
    disk_root, output_root = location or (bulk, out)
    folder = disk_root / arch
    medium = package / 'media' / arch / 'managed-alpha-rescue.img'
    vm = retention['support']
    keys = json.loads((scripts.parent / 'config/c2-credentials.local.json').read_text())[arch]
    fixtures = [(build / 'desktop-app-integration-r1/third-party-apk-r1/media/Notepad-3.0.6.apk',
                 '9184fd374c00d5b1246d0073750e13a9fd759c68fe8e4ba1b73be0c5d2e9b2d0')]
    if arch == 'amd64' and not apk_only:
        fixtures.append((build / 'guided-7zip-r1/fixtures/7z2606-x64.exe',
                         '9b697f65ecc2d9b0152f5ee96d72dde522a7827690349d9307935dacf40f42ec'))
    source = source or folder/'installed.qcow2'
    disk = folder / 'inputs.qcow2'
    require(not disk.exists() and not source.stat().st_mode & 0o222, 'Fresh signed install')
    subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',source,disk],check=True)
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        tmp = Path(tmp)
        media = tmp / 'inputs.tar'
        with tarfile.open(media,'w') as tar:
            for path, digest in fixtures:
                require(sha(path) == digest, path.name)
                tar.add(path,arcname=path.name,recursive=False)
        dev = vm['disk_args'](disk,'qcow2','app-state') + vm['disk_args'](media,'raw','app-inputs',True)
        log = output_root / arch / 'app-inputs.log'
        guest = vm['Guest'](arch,medium,log,tmp,dev,readonly=True,prioritize_os_disk=True)
        try:
            vm['prompt'](guest)
            vm['check'](guest,'test "$(cat /sys/block/vdb/serial)" = app-state; test "$(cat /sys/block/vdc/serial)" = app-inputs; mkdir /run/state')
            guest.send('IFS= read -r key; printf %s "$key" | cryptsetup open --key-file - /dev/vdb6 appstate && echo APP_STATE_OPEN; unset key')
            guest.send(keys['disk'])
            guest.wait('APP_STATE_OPEN')
            vm['check'](guest,'mount /dev/mapper/appstate /run/state; cd /run/state; '
                         'test -f installation-complete; test ! -e zuno-apk-registry/notepad; '
                         'test ! -e zuno-windows/.installed; test ! -e zuno-native/mousepad.squashfs; '
                         'cd zuno-user; tar xf /dev/vdc; ' + ' '.join(
                             f'chown --reference=. {p.name}; chmod 600 {p.name}; echo "{v}  {p.name}" | sha256sum -c;'
                             for p,v in fixtures) + ' cd /; sync; umount /run/state; cryptsetup close appstate')
            guest.shutdown('poweroff -f')
        finally:
            guest.close()
            qa['desktop']['host']['previous']['credentials_absent'](log,keys)
    disk.chmod(0o400)


def apps(ui):
    # The dock can acquire pointer focus a frame after the post-login fade.
    for attempt in range(4):
        try:
            ui.event('ZUNO_DESKTOP PAGE id=4', lambda: ui.click(613,719), 6)
            break
        except RuntimeError:
            if attempt==3 or ui.guest.process.poll() is not None:
                raise
    ui.guest.wait('ZUNO_M105 SNAPSHOT valid=1 status_request=1',timeout=80)


def mousepad(ui, arch, phase):
    native = runpy.run_path(str(scripts/'test-native-editor.py'))
    doc = f'/state/zuno-user/mousepad-{arch}.txt'
    text = f'ZunoOS native document {arch}'
    def enter(char):
        if char == '/':
            ui.q.key('slash')
        else:
            ui.type_text(char)
    apps(ui)
    def observed(label, predicate):
        return qa['observe'](ui,label,predicate,timeout=60)
    if phase in ('remove','reinstall'):
        ui.event('ZUNO_NATIVE_MOUSEPAD remove',lambda:ui.click(340,260))
        observed('removed',lambda t:'install mousepad' in t and 'remove mousepad' not in t)
    if phase in ('seed','reinstall'):
        ui.event('ZUNO_NATIVE_MOUSEPAD install',lambda:ui.click(135,260))
        observed('installed',lambda t:'remove mousepad' in t)
    if phase != 'remove':
        ui.event('ZUNO_NATIVE_MOUSEPAD launch',lambda:ui.click(135,260))
        native['check_until'](lambda:any('mousepad' in r['text'].lower() and int(r['top']) < 85 for r in native['screen_words'](ui.q)),60)
        if phase == 'seed':
            ui.type_text(text)
            chord(ui.q,'ctrl','s')
            time.sleep(1.5)
            chord(ui.q,'ctrl','l')
            time.sleep(.4)
            chord(ui.q,'ctrl','a')
            for c in doc:
                enter(c)
            ui.q.key('ret')
            time.sleep(2)
        native['open_saved_document'](ui.q,doc,enter)
        observed('native-document',lambda t:'native document' in t and 'mousepad' in t)
        chord(ui.q,'ctrl','q')
        time.sleep(1)
    ui.click(353,719)


def create_archive(ui):
    qa['observe'](ui,'initial-workspace',lambda t:'extract' in t and 'favorites' in t)
    with Image.open(ui.out/'initial-workspace.png') as shot:
        rgb=shot.convert('RGB')
        top=next(y for y in range(35,350) if rgb.getpixel((500,y))==(128,128,128))
        left=next(x for x in range(1,500) if rgb.getpixel((x,top+1))==(128,128,128))
    ui.click(left+60,top+148)
    ui.click(left+22,top+62)
    qa['observe'](ui,'add-dialog',lambda t:'archive format' in t or 'add to archive' in t)
    chord(ui.q,'ctrl','a')
    ui.type_text('maple.zip')
    ui.q.key('tab')
    ui.q.key('tab')
    ui.q.key('end')
    ui.snap('zip-format')
    ui.q.key('ret')
    time.sleep(2)
    ui.snap('saved-archive')


def compatibility(ui, arch, app, phase):
    android = app == 'notepad'
    note = 'maple river ' + ('east' if arch == 'arm64' else 'west')
    if phase in ('remove','reinstall'):
        apps(ui)
        qa['launcher_icon'](ui,android,True,'before-removal')
        ui.event('ZUNO_GUIDED REMOVE_REVIEW',lambda:ui.click(740,350) if android else ui.click(540,210))
        ui.snap('keep-data')
        ui.event('ZUNO_GUIDED REMOVED',lambda:ui.click(280,330),1100)
        qa['launcher_icon'](ui,android,False,'icon-removed')
        if phase == 'remove':
            ui.click(353,719)
            return
    if phase in ('seed','reinstall'):
        ui.install()
        qa['launcher_icon'](ui,android,True,'installed')
        if phase == 'seed':
            ui.launch()
            if android:
                qa['seed_note'](ui,note)
            else:
                create_archive(ui)
            return
        ui.click(353,719)
    retention['app_workflow'](note if android else None)(ui)


def app_boot(arch,app,phase,parent,label,slot):
    def workflow(ui):
        time.sleep(1)
        if app == 'mousepad':
            mousepad(ui,arch,phase)
        else:
            compatibility(ui,arch,app,phase)
    desktop = qa['desktop']
    # The final uninstall returns to Home, while the verification phases leave the
    # compatibility app in the foreground. Select the matching shutdown path.
    desktop['exercise'](arch,app,label,parent,'reboot',location=(bulk,out),workflow=workflow,expected_slot=slot,
                        expected_version='1.3.14' if slot=='B' else '1.3.10',
                        home_shutdown=(phase=='remove'))


def series(arch, app):
    require(app != '7zip' or arch == 'amd64','7-Zip track')
    base = out/arch
    folder = bulk/arch
    media = package/'media'/arch
    spec = json.loads((package/'inventory/source-inventory.json').read_bytes())['architectures'][arch]
    keys = json.loads((scripts.parent/'config/c2-credentials.local.json').read_bytes())[arch]
    def step(name, func):
        receipt=base/(app+'-'+name+'.json')
        if receipt.exists():
            record=json.loads(receipt.read_bytes())
            leaf=folder/(record['label']+'.qcow2')
            require(leaf.is_file() and not leaf.stat().st_mode & 0o222,'Frozen checkpoint')
            return record['label']
        attempt=1
        while (base/f'{app}-{name}-{attempt}').exists():
            attempt+=1
        label=f'{app}-{name}-{attempt}'
        leaf=func(label) or label
        receipt.write_text(json.dumps(dict(arch=arch,app=app,stage=name,label=leaf))+'\n')
        print(arch,app,name,'passed',flush=True)
        return leaf

    seed=step('seed',lambda l:app_boot(arch,app,'seed','inputs',l,'A'))
    def update(label):
        common['prior']['picker']['desktop'](arch,seed,label,location=(bulk,out),media_package=package,
                update_manifest=spec['update']['manifest_sha256'],updated_version='1.3.14')
        return label+'-B'
    updated=step('update',update)
    kept=step('verify-B',lambda l:app_boot(arch,app,'reopen',updated,l,'B'))
    def rollback(label):
        retention['control'](arch,folder/(kept+'.qcow2'),folder/(label+'.qcow2'),base/label,'B',{},keys,
                             package_media=media,running_version='1.3.14')
    rolled=step('rollback',rollback)
    step('verify-A',lambda l:app_boot(arch,app,'reopen',rolled,l,'A'))
    # A sibling of the verified B disk tests uninstall/reinstall on the candidate itself.
    reinstalled=step('reinstall-B',lambda l:app_boot(arch,app,'reinstall',kept,l,'B'))
    step('uninstall-B',lambda l:app_boot(arch,app,'remove',reinstalled,l,'B'))


if __name__ == '__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arch',choices=('amd64','arm64'))
    parser.add_argument('phase',choices=('provision','inputs','mousepad','notepad','7zip'))
    args=parser.parse_args()
    if args.phase=='provision':
        provision(args.arch)
    elif args.phase=='inputs':
        add_inputs(args.arch)
    else:
        series(args.arch,args.phase)
