"""Prepare one pinned dual-architecture public request. No private signing access."""
from f18_slotboot import *
from f18_slotbuild import validate
import datetime
leaf='acfd7c9e0f39b9b307fe369d6e74d632b7846cdb00816e1d74fb1eb3283c758a'
purpose='managed-alpha-qemu-slot-confirmation-update'
kit=out.parent/'Offline-Signing'
old=base/'android-installer-1316-r1/Offline-Signing'
signer='sign-managed-alpha-offline.py'
version='1.3.19'
items=[(a,'update',a+'-update-manifest.raucm',a+'-update.cms') for a in arches]
def public_packet(manifests):
    public=base/'a33-managed-alpha-r1/public/update'
    need(digest(subprocess.check_output([openssl,'x509','-in',public/'leaf.pem','-outform','DER']))==leaf,'enrolled update leaf')
    subprocess.run([openssl,'verify','-x509_strict','-check_ss_sig','-crl_check','-trusted',public/'ca.pem','-CRLfile',public/'crl.pem',public/'leaf.pem'],check=True)
    proof=(old/'enrollment.txt').read_bytes()
    need(digest(proof)==enrollment,'offline enrollment')
    request=dict(channel='managed-alpha',purpose=purpose,
        scope='ZunoOS 1.3.19 from 1.3.16 R2, slot confirmation on x86-64 and ARM64 QEMU, updates only',
        enrollment_manifest_sha256=enrollment,leaf_der_sha256={'update':leaf},
        inputs={name:digest(manifests[name]) for _,_,name,_ in items})
    payload=(json.dumps(request,indent=2)+'\n').encode()
    pin=digest(payload)
    original=scripts/signer
    need(sha(original)=='a71e91b67f422f6a392e93026142ba9e4a85e5a3ec430ec6e7b4d60cc579756c','offline signer source')
    text=original.read_text()
    text=text[:text.index('ARCHES =')]+text[text.index('def ssl('):]
    text=text.replace('Sign reviewed Managed Alpha update manifests and rescue template pins offline.', 'Sign the two ZunoOS 1.3.19 QEMU update manifests offline.')
    text=text.replace('    args = parser.parse_args()',"""    parser.add_argument('--check-only',action='store_true',help='Verify public packet without accessing custody')
    args = parser.parse_args()""")
    text=text[:text.index('    update_purposes=')]+f"""    if sha(request_bytes) != '{pin}' or request['purpose'] != '{purpose}':
        parser.error('Only the reviewed 1.3.19 request is allowed')
    roles = ('update',)
    items = {items!r}
    reviewed = {{}}
    print('ZunoOS 1.3.19 Managed Alpha QEMU update signing request')
    print(args.expected_request_sha256)
    for arch, role, name, _ in items:
        data = (args.packet / name).read_bytes()
        if sha(data) != request['inputs'][name]:
            parser.error(f'Input digest mismatch: {{name}}')
        if not {{b'version=1.3.19',b'format=verity',f'compatible=zunoos-managed-alpha-{{arch}}-update'.encode()}} <= set(data.splitlines()):
            parser.error('Unexpected candidate manifest')
        reviewed[name] = data
        print(name,sha(data))
    enroll = args.enrollment or args.packet / 'enrollment.txt'
    if sha(enroll.read_bytes()) != request['enrollment_manifest_sha256']:
        parser.error('This packet does not match the offline enrollment')
    if args.check_only:
        print('Public packet verified')
        return
    if not args.custody.is_dir():
        parser.error('Mount the original offline key image first')
    if args.output.is_symlink():
        parser.error('Refusing a linked public output')
"""+text[text.index("    for role in roles:\n        directory = args.custody"):]
    text=text[:text.index("    print('ZunoOS Managed Alpha QEMU candidate")]+text[text.index("    for role in roles:\n        leaf ="):]
    compile(text,signer,'exec')
    launcher=(old/'sign-offline.sh').read_bytes()
    need(digest(launcher)=='20336d866e93775046f87ced6b5ab820f605b7c724483167ed18ba3c238c34c5','launcher checksum')
    launcher=launcher.replace(b'fcec7b96b113863eb5da05b8a99dd4a7322756d853ca95c3197958485122e101',pin.encode())
    need(launcher.count(pin.encode())==1,'launcher pin')
    launcher=launcher.replace(b'exec /opt/homebrew/bin/python3',b"""if [ "$#" -ne 0 ]; then
    if [ "$#" -ne 1 ] || [ "$1" != "--check-only" ]; then
        echo 'Usage is sh sign-offline.sh [--check-only]' >&2
        exit 2
    fi
fi
shasum -a 256 -c SHA256SUMS
exec /opt/homebrew/bin/python3""").rstrip()+b' "$@"\n'
    need(b'--check-only' in launcher,'launcher preflight')
    files={**manifests,signer:text.encode(),'sign-offline.sh':launcher,'signing-request.json':payload,'enrollment.txt':proof}
    files['SHA256SUMS']=''.join(f'{digest(v)}  {k}\n' for k,v in sorted(files.items())).encode()
    return pin,files
def check_only(d,pin,refusal=None):
    result=subprocess.run([sys.executable,'-IB',d/signer,'--packet',d,'--enrollment',d/'enrollment.txt','--output',d/'unused',
        '--custody',d/'absent','--check-only','--expected-request-sha256',pin],capture_output=True,text=True)
    if refusal:need(result.returncode==2 and refusal in result.stderr,'negative signer check '+refusal)
    else:need(result.returncode==0 and 'Public packet verified' in result.stdout,'public packet '+result.stderr)
    need(not (d/'unused').exists(),'unexpected signer output')
def verify_kit(d,pin,files):
    need({p.name for p in d.iterdir()}==set(files) and all((d/k).read_bytes()==v for k,v in files.items()),'packet readback')
    subprocess.run(['sh','-n',d/'sign-offline.sh'],check=True)
    check_only(d,pin)
    preflight=subprocess.run(['sh','./sign-offline.sh','--check-only'],cwd=d,stdin=subprocess.DEVNULL,
        capture_output=True,check=True,text=True,timeout=20)
    need(pin in preflight.stdout and 'Public packet verified' in preflight.stdout and preflight.stdout.count(': OK')==6,'launcher dry run')
    need(subprocess.run(['sh','./sign-offline.sh','--invalid'],cwd=d,capture_output=True,stdin=subprocess.DEVNULL,timeout=10).returncode==2,'invalid arguments')
def negative_tests(d,pin):
    for _,_,name,_ in items:
        with tempfile.TemporaryDirectory(dir=scratch) as temp:
            copy=Path(temp)/'copy'
            shutil.copytree(d,copy)
            p=copy/name
            p.write_bytes(p.read_bytes().replace(b'version=1.3.19',b'version=1.3.18'))
            check_only(copy,pin,'Input digest mismatch: '+name)
    with tempfile.TemporaryDirectory(dir=scratch) as temp:
        copy=Path(temp)/'copy'
        shutil.copytree(d,copy)
        p=copy/'signing-request.json'
        p.write_bytes(p.read_bytes()+b' ')
        check_only(copy,pin,'Signing request digest differs')
        check_only(copy,sha(p),'Only the reviewed 1.3.19 request')
        (copy/'enrollment.txt').write_bytes(b'untrusted\n')
        shutil.copyfile(d/p.name,p)
        check_only(copy,pin,'does not match the offline enrollment')
def main():
    need(arch=='both' and not os.path.lexists(kit.parent/'public-signatures'),'scope or outputs')
    inv,_=inputs()
    jobs=[]
    reports={}
    manifests={}
    rows=[]
    for cpu in arches:
        b=good('slotbuild',cpu)
        q=good('slotboot',cpu)
        jobs.extend([b,q])
        proof=read(b/'verified.json')
        test=read(q/'verified.json')
        art=scratch/b.name/'artifacts'
        need(proof['parent_index']==ipin and proof['parent_cms']==cpin and proof['version']==version and
             proof['B']['prefix_sha256']==inv[cpu]['root_sha256'] and proof['assembly']==sha(b/'assembly.log'),'source')
        need(proof['preview']==stamp(art.parent/'preview.qcow2') and validate(art,cpu)==proof['artifacts'],'bundle')
        need(test['build']==b.name and test['root']==proof['A']['prefix_sha256']==proof['artifacts']['preview.squashfs']['sha256'],'booted image')
        need([s['case'] for s in test['boots']]==['trial','cold','load','fallback'],'test set')
        for r in test['boots']:
            log=q/cpu/r['case']/'boot.log'
            need(sha(log)==r['log'] and r['healthy']>=r['mark']>r['frame'],'log integrity')
            t=log.read_text(errors='replace')
            need('CONFIRM_RETRY' not in t and t.count('CONFIRM_MARKED slot=')==1 and 'reboot: Power down' in t,'health')
            if r['case']=='fallback':
                need(r['slot']=='B' and r['version']=='1.3.16' and 'HEALTH_FAILED slot=A version=1.3.19' in t and
                     'CONFIRM_MARKED slot=A' not in t and 'HEALTHY slot=B version=1.3.16' in t,'recovery')
            else:
                need(r['version']==version and r['slot']=='A' and 'HEALTHY slot=A version=1.3.19' in t,'candidate')
        load=test['boots'][2]
        need(len(load['workers'])==3 and min(c/e for e,c in load['workers'])>.65 and load['ready']-load['start']>=16.9 and
             load['frame']<load['ready']<=load['mark']<load['stop'],'readiness')
        blob=(b/'update-manifest.raucm').read_bytes()
        need(digest(blob)==proof['artifacts']['update-manifest.raucm']['sha256'],'manifest')
        manifests[cpu+'-update-manifest.raucm']=blob
        reports[cpu]=dict(build=proof,test=test,artifacts=str(art))
        label='ARM64' if cpu=='arm64' else 'x86-64'
        size=proof['artifacts']['preview.squashfs']['size']
        t,c=test['boots'][:2]
        rows.append(f"| {label} | {size:,} | {size-proof['original']:+,} | {t['mark']-t['frame']:.3f} | {c['mark']-c['frame']:.3f} | {load['ready']-load['start']:.3f} | {load['mark']-load['ready']:.3f} |")
    ledger=sorted([read(p) for p in out.parent.glob('slot*-*-*/serial.json')],key=lambda x:x['start'])
    need(all(a['end']<=b['start'] for a,b in zip(ledger,ledger[1:])),'overlap')
    skipped=[s['task'] for s in ledger if s['task'] not in {j.name for j in jobs}]
    need(not any(s['collisions'] for s in ledger),'review collisions')
    extra=''
    if skipped:
        extra=(scripts/'slot-1319-attempts.md').read_text()
        need(all(name in extra for name in skipped),'attempt list')
    pin,files=public_packet(manifests)
    with tempfile.TemporaryDirectory(dir=out) as temp:
        d=Path(temp)/'packet'
        d.mkdir()
        for name,data in files.items():
            with (d/name).open('xb') as stream:stream.write(data)
        verify_kit(d,pin,files)
        negative_tests(d,pin)
        need(not kit.is_symlink(),'kit path')
        if not os.path.lexists(kit):d.rename(kit)
    verify_kit(kit,pin,files)
    print('Kit request',pin,'checksums',sha(kit/'SHA256SUMS'),flush=True)
    write(out/'observations.json',dict(guests=reports,request=pin,kit_files={k:digest(v) for k,v in files.items()},queue=ledger))
    table='\n'.join(rows)
    clock=datetime.datetime.now().astimezone().isoformat(timespec='seconds')
    text=f"""# ZunoOS 1.3.19 · Slot confirmation

{clock} · Managed Alpha QEMU candidate · Private

**Ready for offline update signing.** Both candidate roots booted from slot A, confirmed without retry and survived a cold boot. With RAUC held back for 17 seconds, both still confirmed on their first attempt. When the desktop was masked, neither marked A good. Both returned to signed 1.3.16 B and reached a working login and desktop.

## Build and tests

Both inputs came from confirmed B installations of signed 1.3.16 revision 2. The detached index signature, inventory and installed B payload hashes were checked. 1.3.17 and 1.3.18 identify separate ARM64 experiments. This build carries the common R2 feature set. Its only root changes are the system version and the 320-byte systemd drop-in that waits for RAUC to own its D-Bus name. The existing health checks and rollback policy remain in force.

| QEMU | Root bytes | Change | First boot | Cold boot | RAUC activation under load | Ready to mark |
|---|---:|---:|---:|---:|---:|---:|
{table}

Times use guest seconds. First and cold boot columns measure the interval from first desktop frame to slot confirmation. The last two columns refer to one delayed boot per architecture. These are functional checks, not general performance estimates.

Each target ran with four vCPUs and 4 GiB of RAM. The delayed trial used three CPU workers with measured CPU time above 65% of elapsed time per worker. For that trial only, an A-specific boot parameter delayed RAUC and logged activation, readiness and idle exit. A different disposable child masked the session on A for the fallback check. No delay, fault or instrumentation was put into the candidate payloads. Each case checked the graphical session, visible version and slot, clean shutdown, and guest logs. Both full partition hashes were checked again after cold boot.

The offline assembly compared file contents, types, modes and ownership, extracted the payload from each bundle and checked its digest, then verified the zero-padded trial partition and unchanged B. The host independently checked the verity trees, construction CMS integrity, manifest identities and GPT readbacks. Disposable certificate verification does not establish production trust. The test images staged A directly and selected it in GRUB. Signed installation via the picker remains pending.

The shared queue serialized builds, image readbacks, hashing and guest runs. No monitored collision occurred. Brief external activity could evade sampling. Large files are on Seagate. This directory and the public packet are on Macintosh HD2.

## Offline handoff

The [public signing kit](../Offline-Signing/) accepts exactly two update manifests. Public preflight verified the packet. On disposable copies the signer refused altered manifests for each architecture, an altered enrollment and an altered request even when given a replacement digest. No production key was used. Run **sh sign-offline.sh --check-only** inside the kit to repeat the public preflight without mounting the key drive. For signing, disconnect networking, mount the original encrypted key volume and run **sh sign-offline.sh**. Confirm only the reviewed request with **SIGN-ALPHA**. Use the update leaf passphrase locally. The two public CMS files go to the public-signatures folder beside Offline-Signing.

- Request SHA-256 — `{pin}`
- SHA256SUMS SHA-256 — `{sha(kit/'SHA256SUMS')}`
- [Evidence, root hashes, artifact locations and queue records](observations.json)
- [Evidence checksums](SHA256SUMS)

Once the owner returns both public CMS files, verify the enrolled signatures and repeat the signed picker update, rollback and automatic recovery on both QEMU targets. No new rescue image or release index was requested. This is a candidate, with Beta on hold. Physical ARM64 remains pending. The historical x86-64 panic and the original host slowdown are outside this qualification. Nothing was published or deployed.
"""
    if extra:text+='\n## Excluded attempts\n\n'+extra
    write(out/'Verified-results.md',text)
    archive=out/'source'
    archive.mkdir()
    paths=[scripts/f'f18_{n}.py' for n in ('slotkit','slotboot','slotbuild','common','queue','vm','trial','desktop')]
    paths+=[scripts/n for n in ('slot-confirm-1319.sh','pack-dpkg-backup-update.sh','fresh-apps-ui.py','run-managed-alpha-qemu.py','audit-desktop-update-trial.py')]
    paths+=[scripts.parent/'config/updates'/n for n in ('install-confirmation.sh','zuno-update-health.service.d/20-rauc-ready.conf')]
    for p in paths:shutil.copyfile(p,archive/p.name)
    secrets=[v.encode() for row in read(scripts.parent/'config/c2-credentials.local.json').values() for v in row.values()]
    paths=sorted(p for d in jobs+[kit,out] for p in d.rglob('*') if p.is_file() and p!=out/'console.log')
    for p in paths:
        if p.suffix in ('.txt','.json','.log','.raucm'):
            data=p.read_bytes()
            need(not any(s in data for s in secrets),'private data in '+str(p))
    write(out/'SHA256SUMS',''.join(sha(p)+'  '+os.path.relpath(p,out)+'\n' for p in paths))
    subprocess.run(['shasum','-a','256','--quiet','-c','SHA256SUMS'],cwd=out,check=True)
    print('PASS',len(paths),'files checked')
if __name__=='__main__':main()
