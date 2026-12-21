#!/usr/bin/env python3
"""Generate ZunoOS enrollment keys and export only public enrollment proofs."""

import contextlib, json, plistlib, sys, warnings, getpass as password_io
from getpass import getpass
from hashlib import sha256
import os
from pathlib import Path
import re
import stat
import shutil

REQUEST_PIN = "530193b70b6ebb0d94016627caa46ae315ab86451393775207f164ce57a3c27c"
import subprocess

ROLES = ("update", "rescue", "bootstrap")
PUBLIC = ("ca.pem", "leaf.pem", "crl.pem")
REQUEST = (
    rb"ZUNOOS_ENROLLMENT_V1\nchannel=(managed-alpha|qualification)\n"
    rb"architectures=amd64,arm64\nnonce=[0-9a-f]{64}\n"
)
CA_CONFIG = """[ca]
default_ca = issuer
[issuer]
dir = .
database = $dir/index
new_certs_dir = $dir/issued
certificate = $dir/ca.pem
private_key = $dir/ca.key.pem
serial = $dir/serial
crlnumber = $dir/crlnumber
default_days = 90
default_crl_days = 30
default_md = sha256
policy = subject
[subject]
commonName = supplied
[signer]
basicConstraints = critical,CA:false
keyUsage = critical,digitalSignature
extendedKeyUsage = critical,codeSigning
subjectKeyIdentifier = hash
authorityKeyIdentifier = keyid:always
"""


def ssl(openssl, directory, *args, unlock=None):
    result = subprocess.run(
        [openssl, *args], cwd=directory,
        input=(unlock + "\n").encode() if unlock is not None else b"",
        capture_output=True,
    )
    if result.returncode:
        raise RuntimeError(f"OpenSSL {args[0]} failed. Check the input and passphrase.")
    return result.stdout


def create_role(openssl, src, dest, role, channel, unlocks):
    src.mkdir()
    dest.mkdir()
    (src / "issued").mkdir()
    (src / "index").touch()
    (src / "serial").write_text("1000\n")
    (src / "crlnumber").write_text("1000\n")
    (src / "ca.cnf").write_text(CA_CONFIG)
    for kind in ("ca", "leaf"):
        key = f"{kind}.key.pem"
        ssl(openssl, src, "genpkey", "-algorithm", "RSA", "-pkeyopt",
            "rsa_keygen_bits:4096", "-aes-256-cbc", "-pass", "stdin", "-out", key,
            unlock=unlocks[role, kind])
        with (src / key).open("rb") as handle:
            if handle.readline().rstrip() != b"-----BEGIN ENCRYPTED PRIVATE KEY-----":
                raise RuntimeError("expected an encrypted PKCS#8 key")
    ssl(openssl, src, "req", "-new", "-x509", "-sha256", "-days", "1825", "-key", "ca.key.pem",
        "-passin", "stdin", "-subj", f"/CN=ZunoOS {channel} {role} CA",
        "-addext", "basicConstraints=critical,CA:true,pathlen:0",
        "-addext", "keyUsage=critical,keyCertSign,cRLSign", "-addext", "subjectKeyIdentifier=hash",
        "-addext", "authorityKeyIdentifier=keyid:always", "-out", "ca.pem", unlock=unlocks[role, "ca"])
    ssl(openssl, src, "req", "-new", "-sha256", "-key", "leaf.key.pem", "-passin", "stdin",
        "-subj", f"/CN=ZunoOS {channel} {role} signer", "-out", "leaf.csr", unlock=unlocks[role, "leaf"])
    ssl(openssl, src, "ca", "-batch", "-notext", "-config", "ca.cnf", "-passin", "stdin",
        "-extensions", "signer", "-in", "leaf.csr", "-out", "leaf.pem", unlock=unlocks[role, "ca"])
    ssl(openssl, src, "ca", "-config", "ca.cnf", "-passin", "stdin", "-gencrl",
        "-out", "crl.pem", unlock=unlocks[role, "ca"])
    for name in PUBLIC:
        shutil.copyfile(src / name, dest / name)


OPENSSL = '/opt/homebrew/opt/openssl@3/bin/openssl'
HDI = '/usr/bin/hdiutil'
DISKS = {
    'master': ('Seagate', '6DCE1E25-42E5-363A-8FF5-2939293D9D56'),
    'A': ('Lacie 4TB', '95AAC67D-1BCC-4A29-97A7-A3490FFE1CD5'),
    'B': ('Lacie 5TB', '1EBD6397-9D8A-4FAA-A893-62C20D89EB40'),
    'public': ('Macintosh HD2', 'E5E3172D-9F03-45B3-BF4D-72AB41AFFC0A'),
}
ROOT = Path(__file__).resolve().parent
EXPORT = Path('/Volumes/Macintosh HD2/ZunoOS/managed-alpha-1319-r6-public')
FILES = ('ca.cnf', 'ca.key.pem', 'ca.pem', 'crl.pem', 'crlnumber', 'crlnumber.old',
         'index', 'index.attr', 'index.old', 'issued/1000.pem', 'leaf.csr',
         'leaf.key.pem', 'leaf.pem', 'serial', 'serial.old')
PUB = ['public-enrollment/enrollment.txt'] + [
    f'public-enrollment/{r}/{n}' for r in ROLES for n in (*PUBLIC, 'proof.cms')]
TREE = PUB + [f'private/{r}/{n}' for r in ROLES for n in FILES]
KEYS = [(r, k) for r in ROLES for k in ('ca', 'leaf')]


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(data):
    return sha256(data).hexdigest()


def put(path, data):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with path.open('xb') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    require(path.read_bytes() == data, 'File readback failed')


def platform_cmd(*cmd, secret=None):
    data = secret.encode() + b'\0' if secret is not None else b''
    proc = subprocess.run(cmd, input=data, capture_output=True)
    require(proc.returncode == 0, f'{Path(cmd[0]).name} {cmd[1]} failed for {cmd[-1]}. Check the drive and passphrase.')
    return proc.stdout


def disk(which, write=True):
    label, uuid = DISKS[which]
    mount = Path('/Volumes') / label
    require(mount.is_mount() and mount.resolve() == mount, f'Connect {label}')
    meta = plistlib.loads(platform_cmd('/usr/sbin/diskutil','info','-plist',mount))
    require(meta['VolumeUUID'] == uuid and meta['MountPoint'] == str(mount)
            and (not write or meta['WritableVolume']), f'Check identity and mount of {label}')
    stores = meta.get('APFSPhysicalStores', [])
    require(len(stores) <= 1, 'Use a single physical store')
    physical = stores[0]['APFSPhysicalStore'] if stores else meta['ParentWholeDisk']
    return mount, re.sub(r's[0-9]+$', '', physical)


def image_path(which):
    return Path('/Volumes') / DISKS[which][0] / f'ZunoOS-1.3.19-R6-{which}.dmg'


def preflight(mode):
    targets = ['master','A','B','public'] if mode in ('create','resume') else [mode, 'public']
    require(len({disk(k,mode in ('create','resume'))[1] for k in targets}) == len(targets),
            'The disks must be physically distinct')
    require(ROOT == EXPORT.parent / 'releases/Managed-Alpha-1.3.19-R6-Offline-Enrollment'
            and EXPORT.parent.resolve() == EXPORT.parent, 'Run from the verified HD2 kit')
    require(ssl(OPENSSL,None,'version').startswith(b'OpenSSL 3.'), 'OpenSSL 3 required')
    if mode in ('create','resume'):
        require(not os.path.lexists(EXPORT), 'Public export already exists. Use a check command.')
        for k in ('master','A','B'):
            p = image_path(k)
            require(shutil.disk_usage(p.parent).free > 64*1024**2, 'Insufficient space')
            if mode == 'create':
                require(not os.path.lexists(p), f'Already present. Never overwrite {p}')
            elif k == 'master' or os.path.lexists(p):
                require(p.resolve()==p and p.is_file(), f'Check {p}')
    else:
        require(not Path('/Volumes/Seagate').exists(), 'Disconnect the original Seagate before the independent check')


def create_image(p, secret, label):
    require(not os.path.lexists(p), f'Already exists {p}')
    platform_cmd(HDI,'create','-size','24m','-type','UDIF','-fs','HFS+','-volname',label,
                 '-encryption','AES-256','-stdinpass','-nospotlight',p,secret=secret)


@contextlib.contextmanager
def mounted(p, secret, readonly=True):
    require(p.is_file() and p.resolve()==p, 'Invalid image path')
    info = plistlib.loads(platform_cmd(HDI,'isencrypted','-plist',p))
    require(info['encrypted'] and info['passphrase-count']==1, 'Expected encrypted disk image')
    flags = ['-readonly'] if readonly else []
    entries = plistlib.loads(platform_cmd(HDI,'attach','-plist','-nobrowse','-noautoopen',
                                         *flags,'-stdinpass',p,secret=secret))['system-entities']
    mounted_parts = [e for e in entries if e.get('mount-point')]
    try:
        require(len(mounted_parts)==1,'Expected a single mounted filesystem')
        mount = Path(mounted_parts[0]['mount-point'])
        require(mount.is_mount() and mount.resolve()==mount and mount.parent==Path('/Volumes')
                and bool(os.statvfs(mount).f_flag & os.ST_RDONLY)==readonly, 'Wrong mount mode')
        yield mount/'ZunoOS-Alpha', info['uuid']
    finally:
        platform_cmd(HDI,'detach',entries[0]['dev-entry'])


def generate(folder, request, unlocks):
    match = re.fullmatch(REQUEST,request)
    require(match is not None,'Enrollment request format')
    channel = match[1].decode()
    folder.mkdir(mode=0o700)
    private, public = folder/'private', folder/'public-enrollment'
    private.mkdir()
    public.mkdir()
    for role in ROLES:
        create_role(OPENSSL,private/role,public/role,role,channel,unlocks)
    manifest = public/'enrollment.txt'
    entries = ''.join(f'{digest((public/r/n).read_bytes())}  {r}/{n}\n' for r in ROLES for n in PUBLIC)
    put(manifest,request + entries.encode())
    for r in ROLES:
        proof = ssl(OPENSSL,private/r,'cms','-sign','-binary','-nocerts','-md','sha256',
                    '-in',manifest,'-signer','leaf.pem','-inkey','leaf.key.pem','-passin','stdin',
                    '-outform','DER',unlock=unlocks[r,'leaf'])
        put(public/r/'proof.cms',proof)


def read_tree(folder):
    require(folder.resolve()==folder and folder.is_dir(),'Invalid custody folder')
    data={}
    for name in TREE:
        p=folder/name
        require(p.resolve()==p and p.is_file() and p.stat().st_nlink==1
                and p.stat().st_size<=65536, f'Invalid required file {name}')
        data[name]=p.read_bytes()
    for name in PUB:
        require(b'PRIVATE KEY' not in data[name], 'Invalid public export')
    return data


def validate(folder, request, unlocks, expected=None):
    tree=read_tree(folder)
    if expected is not None:
        require(tree==expected,'Custody file mismatch')
    entries=''.join(f'{digest(tree[f"public-enrollment/{r}/{n}"])}  {r}/{n}\n'
                    for r in ROLES for n in PUBLIC)
    manifest=request+entries.encode()
    require(tree[PUB[0]]==manifest,'Wrong enrollment request or public file')
    distinct=set()
    for role in ROLES:
        private=folder/'private'/role
        public=folder/'public-enrollment'/role
        for name in PUBLIC:
            require((private/name).read_bytes()==(public/name).read_bytes(),'Private certificate set differs')
        require((private/'issued/1000.pem').read_bytes()==(public/'leaf.pem').read_bytes(),'Issued certificate mismatch')
        require((private/'ca.cnf').read_bytes()==CA_CONFIG.encode(),'CA configuration mismatch')
        for kind in ('ca','leaf'):
            key=private/(kind+'.key.pem')
            require(key.read_bytes().startswith(b'-----BEGIN ENCRYPTED PRIVATE KEY-----\n'),'Expected encrypted PKCS#8')
            pub=ssl(OPENSSL,private,'pkey','-in',key,'-passin','stdin','-pubout',unlock=unlocks[role,kind])
            require(pub==ssl(OPENSSL,public,'x509','-in',kind+'.pem','-noout','-pubkey'),'Key identity mismatch')
            distinct.add(pub)
        ssl(OPENSSL,public,'verify','-x509_strict','-check_ss_sig','-crl_check','-trusted','ca.pem',
            '-CRLfile','crl.pem','leaf.pem')
        signed=ssl(OPENSSL,public,'cms','-verify','-binary','-inform','DER','-in','proof.cms',
                   '-content','../enrollment.txt','-purpose','any','-x509_strict','-nointern',
                   '-certfile','leaf.pem','-no-CApath','-no-CAstore','-CAfile','ca.pem')
        require(signed==manifest,'Proof mismatch')
    require(len(distinct)==6,'Repeated key')
    return tree


def record(folder, request, unlocks, which, uuid, tree):
    doc=dict(candidate='1.3.19-R6',image=which,uuid=uuid,request_sha256=digest(request),
             manifest_sha256=digest(tree[PUB[0]]),keys_checked=6,files_checked=len(tree),read_only=True)
    data=(json.dumps(doc,sort_keys=True)+'\n').encode()
    result={which+'/receipt.json':data}
    for role in ROLES:
        private=folder/'private'/role
        # Sign a short readback receipt from the reattached copy, using a pipe for the passphrase.
        rd,wr=os.pipe()
        try:
            with os.fdopen(wr,'wb') as f:
                f.write((unlocks[role,'leaf']+'\n').encode())
            p=subprocess.run([OPENSSL,'cms','-sign','-binary','-nocerts','-md','sha256',
                              '-signer','leaf.pem','-inkey','leaf.key.pem','-passin',f'fd:{rd}',
                              '-outform','DER'],cwd=private,input=data,pass_fds=(rd,),capture_output=True)
            require(p.returncode==0, 'Receipt creation failed')
            result[f'{which}/{role}.cms']=p.stdout
        finally:
            os.close(rd)
    return result


def check_records(root, request, pin):
    require(root.is_dir() and root.resolve()==root,'Invalid public directory')
    pub=root/'public-enrollment'
    manifest=(pub/'enrollment.txt').read_bytes()
    require(digest(manifest)==pin and manifest.startswith(request),'Public manifest mismatch')
    seen=set()
    for which in ('master','A','B'):
        f=root/which/'receipt.json'
        doc=json.loads(f.read_bytes())
        require(doc==dict(candidate='1.3.19-R6',image=which,uuid=doc['uuid'],request_sha256=digest(request),
                          manifest_sha256=pin,keys_checked=6,files_checked=len(TREE),read_only=True),'Bad receipt fields')
        seen.add(doc['uuid'])
        for role in ROLES:
            data=ssl(OPENSSL,pub/role,'cms','-verify','-binary','-inform','DER','-in',root/which/(role+'.cms'),
                     '-content',f,'-purpose','any','-x509_strict','-nointern','-certfile','leaf.pem',
                     '-no-CApath','-no-CAstore','-CAfile','ca.pem')
            require(data==f.read_bytes(),'Bad readback signature')
    require(len(seen)==3,'Images must be independent')


def issue(request, paths, secrets, unlocks, export, resume=False, production=False):
    require(len(set(paths.values()))==3 and not os.path.lexists(export),'Duplicate output')
    phrases=[*secrets.values(),*unlocks.values()]
    require(len(phrases)==len(set(phrases))==9 and all(valid(v) for v in phrases),'Use nine distinct passphrases')
    if not resume:
        require(all(not os.path.lexists(p) for p in paths.values()),'Output exists')
    original=None
    receipts={}
    seen=set()
    for which in ('master','A','B'):
        p,secret=paths[which],secrets[which]
        if production:
            require(p.parent==disk(which)[0],'Volume changed')
        if not (resume and os.path.lexists(p)):
            require(which!='master' or not resume,'Original missing')
            print('Creating new encrypted image',p.name,flush=True)
            create_image(p,secret,'ZunoOS R6 '+which)
            with mounted(p,secret,False) as (folder,_):
                if which=='master':
                    generate(folder,request,unlocks)
                else:
                    folder.mkdir()
                    for name,data in original.items():
                        put(folder/name,data)
        with mounted(p,secret) as (folder,uuid):
            require(uuid not in seen,'Duplicate image ID')
            seen.add(uuid)
            tree=validate(folder,request,unlocks,original)
            if original is None:
                original=tree
            receipts.update(record(folder,request,unlocks,which,uuid,tree))
        print(which,'detached after read-only verification',flush=True)
    if production:
        disk('public')
    export.mkdir(mode=0o700)
    for name,data in {**{n:original[n] for n in PUB},**receipts}.items():
        require(b'PRIVATE KEY' not in data,'Unexpected private material')
        put(export/name,data)
    pin=digest(original[PUB[0]])
    check_records(export,request,pin)
    print('Enrollment manifest SHA-256:',pin)
    print('Public export:',export)
    return pin


def valid(value):
    return len(value)>=16 and len(value.encode())<=240 and value.isprintable() and value==value.strip()


def collect(mode):
    used=set()
    def ask(name,new=False):
        while True:
            word=getpass('Passphrase for '+name+': ')
            if not valid(word) or word in used:
                print('Use at least 16 characters, no surrounding spaces and a different passphrase for every prompt.')
            elif new and word!=getpass('Confirm '+name+': '):
                print('Confirmation did not match.')
            else:
                used.add(word)
                return word
    keys={k:ask(f'#{i} {k[0]} {k[1]}',mode=='create') for i,k in enumerate(KEYS,1)}
    which=('master','A','B') if mode in ('create','resume') else (mode,)
    passwords={k:ask('image '+k+' on '+DISKS[k][0],mode=='create' or
                     (mode=='resume' and not image_path(k).exists())) for k in which}
    return keys,passwords


def main():
    os.umask(0o077)
    warnings.simplefilter('error',password_io.GetPassWarning)
    require(len(sys.argv)==2 and sys.argv[1] in ('create','resume','A','B','preflight'),'Choose create, resume, A, B or preflight')
    mode=sys.argv[1]
    request=(ROOT/'request.txt').read_bytes()
    require(digest(request)==REQUEST_PIN and re.fullmatch(REQUEST,request)[1]==b'managed-alpha','Wrong R6 request')
    preflight('create' if mode=='preflight' else mode)
    if mode=='preflight':
        print('R6 targets checked. No production material created.')
        return
    require(sys.stdin.isatty() and sys.stdout.isatty(),'Use a local terminal')
    with open('/dev/tty'):
        pass
    print('Only continue offline. R6 request SHA-256',REQUEST_PIN)
    word={'create':'ENROLL-R6','resume':'RESUME-R6','A':'CHECK-R6-A','B':'CHECK-R6-B'}[mode]
    require(input('Type '+word+' to continue: ')==word,'Cancelled')
    pin=None
    if mode in ('A','B'):
        pin=input('Previously recorded enrollment manifest SHA-256: ').strip()
        require(re.fullmatch('[0-9a-f]{64}',pin),'Invalid digest')
        check_records(EXPORT,request,pin)
    keys,passwords=collect(mode)
    if mode in ('A','B'):
        with mounted(image_path(mode),passwords[mode]) as (folder,uuid):
            require(uuid==json.loads((EXPORT/mode/'receipt.json').read_bytes())['uuid'],'Wrong backup')
            tree=validate(folder,request,keys)
            require(digest(tree[PUB[0]])==pin,'Wrong enrollment')
        print('Independent read-only check passed for',mode,pin)
    else:
        issue(request,{k:image_path(k) for k in passwords},passwords,keys,EXPORT,mode=='resume',True)


if __name__=='__main__':
    try:
        main()
    except (OSError,ValueError,RuntimeError,EOFError,KeyboardInterrupt) as exc:
        raise SystemExit(f'R6 stopped. Preserve all existing files. {exc}')
