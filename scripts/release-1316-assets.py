"""Allowlist test media, then verify the GitHub asset set against local receipts."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

os.umask(0o077)
repo = Path(__file__).resolve().parents[1]
work = Path('/Volumes/Macintosh HD2/ZunoOS/build/android-installer-1316-r1')
out = work / 'tester-media'
stage = Path('/Volumes/Seagate/ZunoOS-android-installer-1316-r1/tester-media')
guide = 'ZunoOS-1.3.16-QEMU-Test-Guide.md'
tag = 'v1.3.16-managed-alpha.1'
slug = 'appajid/ZunoOS'
url = f'https://github.com/{slug}/releases/tag/{tag}'
proof = json.loads((work/'signed-bundle-verification.json').read_text())['architectures']


def require(ok, what):
    if not ok:
        raise ValueError(what)


def digest(p):
    with p.open('rb') as src:
        return hashlib.file_digest(src, 'sha256').hexdigest()


def write(name, data):
    (out/name).write_text(json.dumps(data, indent=2, sort_keys=True)+'\n')


def prepare():
    entries = {}
    for arch,label in [('amd64','x86-64'),('arm64','arm64')]:
        r = json.loads((out/(arch+'.json')).read_text())
        require(r['asset']==f'ZunoOS-{label}-QEMU-installer-1.3.10-picker.img.zst', arch)
        entries[r['asset']] = r['compressed_bytes'],r['compressed_sha256']
        entries[f'ZunoOS-{label}-1.3.16.raucb'] = proof[arch]['bundle_bytes'],proof[arch]['bundle_sha256']
    require({p.name for p in stage.iterdir()} <= set(entries)|{guide,'SHA256SUMS'},'Unexpected staged file')
    for name,(size,_) in entries.items():
        p = stage/name
        require(not p.is_symlink() and p.is_file() and p.stat().st_size==size, name)
    doc = repo/'docs'/guide
    entries[guide] = doc.stat().st_size,digest(doc)
    sums = ''.join(f'{sha}  {name}\n' for name,(_,sha) in sorted(entries.items())).encode()
    for name,content in [(guide,doc.read_bytes()),('SHA256SUMS',sums)]:
        for folder in (stage,out):
            p = folder/name
            if not p.exists():
                with p.open('xb') as dst:
                    dst.write(content)
            require(not p.is_symlink() and p.read_bytes()==content, name)
    subprocess.run(['shasum','-a','256','--quiet','-c','SHA256SUMS'],cwd=stage,check=True)
    entries['SHA256SUMS'] = len(sums),digest(stage/'SHA256SUMS')
    write('expected-assets.json',{k:{'size':size,'digest':'sha256:'+sha} for k,(size,sha) in entries.items()})
    print('Local readback passed. SHA256SUMS',entries['SHA256SUMS'])


def verify(draft):
    expected = json.loads((out/'expected-assets.json').read_text())
    target = '479856326' if draft else 'tags/'+tag
    data = json.loads(subprocess.check_output(['gh','api',f'repos/{slug}/releases/{target}']))
    require(data['id']==479856326 and data['tag_name']==tag and data['draft'] is draft and
            data['prerelease'] is True and (draft or data['html_url']==url),'Release metadata')
    assets = data['assets']
    require(len(assets)==len(expected)==6 and {a['name'] for a in assets}==set(expected),'Asset set')
    for a in assets:
        require(a['state']=='uploaded' and all(a[k]==v for k,v in expected[a['name']].items()),a['name'])
    key = 'draft' if draft else 'public'
    receipt = {k:data[k] for k in ('id','tag_name','html_url','prerelease','draft','published_at')}
    receipt['assets'] = [{k:a[k] for k in ('name','size','digest','state','browser_download_url')} for a in assets]
    write(key+'-github.json',receipt)
    print(key, data['html_url'],len(assets),'digests matched')


if __name__=='__main__':
    {'prepare':prepare,'draft':lambda:verify(True),'public':lambda:verify(False)}[sys.argv[1]]()
