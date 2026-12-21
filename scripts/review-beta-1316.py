"""Reconcile existing evidence. Does not boot guests, sign packages or change a release."""
import hashlib,json,runpy,subprocess,sys,os
from pathlib import Path
import release_readiness as policy

scripts=Path(__file__).resolve().parent
repo=scripts.parent
build=(repo/'build').resolve(strict=True)
work=build/'android-installer-1316-r1'
media=work/'tester-media'
stage=Path('/Volumes/Seagate/ZunoOS-android-installer-1316-r1/tester-media')
dest=build/'beta-readiness-1316-r1'
tag='v1.3.16-managed-alpha.1'
pin={
'.':'68d2e4a3094e9fa46a9f6d308ef19a7e5fbf8519fc1ed4c86d3bdf859f3ba76e',
'signed-tests':'ea56dbd82f3f3e4c0cac30da435a37f07aad7eedd31849d4b8ae02a54afa4830',
'tester-media':'734072d3d3d798bc5c4cd3f1edbd901ed6a5503e1f49ddc203f9efb416161a68',
'automatic-rollback':'2f78de16cfcd3ced85deb10e25317021f9cd7961920653650c9567a274ec37f3',
'recovered-picker-retry':'0405e57dea30af79119f8b642cf6ce480224b896dd04e1a95ff12cba808a3c83',
'startup-stability-r1':'abe09fd0488148e13c17509e93ca9142f571ead644f14309b1a923e1ef1f79ef',
'kernel-load-1316-r1':'0262f56a235808a261e609461d3b37d2d4e3f85d402bf13bd111390bc1023b7d'}

def require(ok,why):
    if not ok: raise ValueError(why)
def read(p): return json.loads(p.read_bytes())
def sha(p):
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def write(name,data):
    (dest/name).write_text(json.dumps(data,indent=2,sort_keys=True)+'\n')
def manifest(p,expected=None):
    digest=sha(p)
    if expected: require(digest==expected,'Changed evidence '+str(p))
    files=set()
    for line in p.read_text().splitlines():
        want,name=line.split('  ',1)
        path=(p.parent/name).resolve(strict=True)
        require(path.is_relative_to(p.parent) and path not in files and sha(path)==want,'Evidence mismatch '+name)
        files.add(path)
    require(files,'Empty receipt')
    return {'sha256':digest,'entries':len(files)}
def script(name): return runpy.run_path(str(scripts/(name+'.py')))
def assets():
    expected=read(media/'expected-assets.json')
    live=json.loads(subprocess.check_output(['gh','api','repos/appajid/ZunoOS/releases/tags/'+tag]))
    require(live['tag_name']==tag and live['id']==479856326 and live['draft'] is False and live['prerelease'] is True,'Release')
    require(len(live['assets'])==len(expected)==6 and set(expected)=={p.name for p in stage.iterdir()},'Asset set')
    current={a['name']:{'digest':a['digest'],'size':a['size']} for a in live['assets'] if a['state']=='uploaded'}
    require(current==expected,'GitHub metadata')
    for name,item in expected.items():
        path=stage/name
        require(path.is_file() and not path.is_symlink() and path.stat().st_size==item['size'] and 'sha256:'+sha(path)==item['digest'],name)
    require((media/'SHA256SUMS').read_bytes()==(stage/'SHA256SUMS').read_bytes(),'Checksum list')
    require({name:'sha256:'+h for h,name in (s.split('  ',1) for s in (stage/'SHA256SUMS').read_text().splitlines())}==
            {name:r['digest'] for name,r in current.items() if name!='SHA256SUMS'},'Digest list')
    base={}
    for arch in ('amd64','arm64'):
        data=read(media/(arch+'.json'))
        with subprocess.Popen(['zstd','-dc',stage/data['asset']],stdout=subprocess.PIPE) as proc:
            raw=hashlib.file_digest(proc.stdout,'sha256').hexdigest()
        require(proc.returncode==0 and raw==data['uncompressed_sha256']==read(work/'automatic-rollback'/arch/'source.json')['rescue_sha256'],'Installer bytes')
        base[arch]=raw
        asset=read(media/arch/'result.json')['asset']
        sig=(work/'public-signatures'/(arch+'-update.cms')).read_bytes()
        with (stage/asset).open('rb') as f:
            f.seek(-8,2)
            require(int.from_bytes(f.read(8),'big')==len(sig),'Signature length')
            f.seek(-8-len(sig),2)
            require(f.read(len(sig))==sig and current[asset]['digest']=='sha256:'+read(media/arch/'result.json')['proof']['bundle_sha256'],'Embedded signature')
    return dict(tag=tag,url=live['html_url'],prerelease=True,assets=current,raw_installers=base)
def main():
    os.umask(0o077)
    require(build==Path('/Volumes/Macintosh HD2/ZunoOS/build') and stage.resolve(strict=True)==stage,'Volumes')
    dest.mkdir(exist_ok=True)
    require(dest.resolve()==dest,'Review location')
    if sys.argv[1]=='assets':
        details=assets()
        write('release-assets.json',details)
        print('Live GitHub and six local assets, two raw installers and embedded CMS matched')
    elif sys.argv[1]=='receipts':
        current={k:manifest(work/k/'Evidence-SHA256SUMS',v) for k,v in pin.items()}
        previous={p.parent.name:manifest(p) for p in sorted((build/'managed-alpha-1314-index-r1').glob('*/Evidence-SHA256SUMS'))}
        write('receipts.json',{'1.3.16':current,'1.3.14-historical':previous})
        print('Current, historical entries',*[sum(d['entries'] for d in group.values()) for group in [current,previous]])
    elif sys.argv[1]=='review':
        review()
    else:
        raise ValueError('Choose assets, receipts or review')

# A bounded finding credits relevant work without closing a broader checklist row.
remaining={
'baseline':'Repeat the full ordinary first-boot and cold-persistence desktop workflow, including first input and Files, on the frozen candidate.',
'accounts-session':'Bind account provisioning, refusal, logout/crash cleanup, lock, wake and authorization results to the candidate.',
'trust-updates':'Sign and verify the package index, reject an altered index, repeat wrong architecture, signer, payload, clock and revocation controls as applicable, and document the hardware trust scope.',
'install-recovery':'Rehearse new blank workspace to first update and recovery, failed-first-update fallback and retry, interrupted update, disk unlock and data recovery.',
'desktop-accessibility':'Verify the current native Files and Trash, accessibility navigation, scaling, input methods, hotplug and diagnostic export matrix.',
'resources-reliability':'Resolve the historical panic risk on the shared kernel, review input delays and confirm boot, idle, launch and low-memory budgets.',
'compatibility-scope':'Qualify install, use, save, reopen, rollback and removal with the matching runtime packs. Cover the Linux app and both required compatibility families on every advertised architecture.',
'supply-chain':'Complete the candidate inventory, reproducibility, sources, redistribution review, patch ownership and signed distribution provenance.',
'operator-guidance':'Finish and rehearse the supported install, rollback, recovery, diagnostics and feedback instructions with the actual tester assets.',
'physical-amd64':'Qualify a hardware-specific image on the ThinkPad 3259T2Q. The QEMU assets are unsuitable for physical installation.',
'physical-arm64':'Pending. Continue QEMU only. Required for dual-hardware Beta.',
'alpha-feedback':'Document representative use, repeated upgrades and recovery, tester feedback, severity triage and blocker closure.'}

def review():
    require(sys.argv[1]=='review','Expected assets, receipts or review')
    rec=read(dest/'receipts.json')['1.3.16']
    require({k:v['sha256'] for k,v in rec.items()}==pin,'Pinned review input')
    for k,digest in pin.items():
        require(manifest(work/k/'Evidence-SHA256SUMS',digest)==rec[k],k)
    assets=read(dest/'release-assets.json')
    require(assets['assets']==read(media/'expected-assets.json') and assets['tag']==tag and assets['prerelease'],'Release identity')
    signed=script('report-signed-1316-notepad')
    auto=script('report-1316-automatic-rollback')
    retry=script('retry-signed-1316-notepad')
    tester=script('report-1316-tester-media')
    checks=script('report-stability-1316')
    startup=read(work/'startup-stability-r1/Results.json')
    records={}
    for arch in ('amd64','arm64'):
        print('Reviewing',arch,flush=True)
        records[arch]={'media':tester['verify_media'](arch),'signed':signed['inspect'](arch),
            'automatic':auto['inspect'](arch)}
        orig=read(work/'signed-tests'/arch/'note-records.json')['seed']
        rr=work/'recovered-picker-retry'/arch
        for phase in ('picker','updated','cold'):
            retry['check_trace'](arch,phase)
        snapshots=read(rr/'note-records.json')
        require(set(snapshots)=={'seed','staged','updated','cold'} and all(v==orig for v in snapshots.values()),'Retry data')
        roots=read(rr/'roots.json')
        require(roots==read(work/'signed-tests'/arch/'roots.json') and roots['B']==read(media/arch/'result.json')['root'],'Slot continuity')
        require(checks['check_arch'](arch)==startup['architectures'][arch],'Startup replay')
        records[arch].update(retry_on_B=True,roots=roots,original_note=orig['note'],ordinary_startup_boots=7)
    require(checks['review_logs']()==startup['review'] and checks['check_sidebar']()==startup['arm64_sidebar'],'Extra runs')
    require(json.loads(json.dumps(checks['observation']()))==startup['diagnostic'],'Observer records')
    crash=checks['panic']['analyze']()
    require(json.loads(json.dumps(crash))==startup['historical_panic'],'Historical crash')
    check=script('check-kernel-load-1316')
    kd=work/'kernel-load-1316-r1'
    load=read(kd/'Results.json')
    require(set(load['trials'])=={'load1','load2','load3'},'Loaded tests')
    for name,result in {**load['trials'],'cold':load['cold']}.items():
        require(check['validate'](name)==result and read(kd/'amd64'/name/'root.json')==records['amd64']['roots']['B'],name)
    check['aux']['check_records'](read(kd/'amd64/audit.json')['records'])
    require(load['totals']['active_minutes']==21 and load['totals']['oom_kills']==0,'Load results')
    print('QEMU log, screenshot, signature and checkpoint rechecks passed',flush=True)
    test=subprocess.run([sys.executable,scripts/'test_release_readiness.py'],capture_output=True,text=True,check=True)
    (dest/'admission-tests.txt').write_text(test.stdout+test.stderr)
    identity=sha(stage/'SHA256SUMS')
    require('sha256:'+identity==assets['assets']['SHA256SUMS']['digest'],'Inventory identity')
    candidate=tag+'@sha256:'+identity
    write('verified-observations.json',dict(candidate_id=candidate,architectures=records,load=load['totals'],
        earlier_panic_trace=crash['trace_sha256'],historical_panic_resolved=False,
        scope='Retained QEMU evidence and release files rechecked. No new boot or hardware test.',
        checker_sha256=sha(scripts/'release_readiness.py'),reviewer_sha256=sha(Path(__file__))))
    # Human-reviewed scope of this exact tag. The checker validates supplied
    # records. It does not infer missing acceptance tests or authorize release.
    scope={
        'baseline':('bounded','Both ordinary desktops, first updates and persistent Android notes verified. The full A1 native workflow was not covered.'),
        'accounts-session':('bounded','Graphical logins passed. Earlier account refusal and cleanup results apply to older roots.'),
        'trust-updates':('bounded','Both enrolled CMS and payload verification paths passed. The six assets contain no signed 1.3.16 index.'),
        'install-recovery':('bounded','Existing 1.3.10 desktops updated. Manual and automatic rollback plus retry used a 1.3.15 parent.'),
        'desktop-accessibility':('bounded','Launcher, picker, guided installer and tablet UI were exercised. Broader 1.3.14 checks are historical.'),
        'resources-reliability':('bounded','Three x86 load runs and 14 ordinary boots passed. Earlier panic unresolved, input lag and variable launch times remain.'),
        'compatibility-scope':('bounded','Lab Notepad install and data continuity passed. The earlier complete app lifecycle evidence belongs to 1.3.14.'),
        'supply-chain':('bounded','Six release asset digests match. The QEMU release excludes optional packs. No complete Beta distribution review supplied.'),
        'operator-guidance':('bounded','QEMU test and issue instructions are published. Hardware and Beta recovery guidance remain open.'),
        'physical-amd64':('pending','The old ThinkPad live image is distinct from this release.'),
        'physical-arm64':('pending','QEMU only by owner direction.'),
        'alpha-feedback':('pending','No representative 1.3.16 field-use and triage record in the reviewed evidence.')}
    for track,arches in policy.TRACKS.items():
        gates=[dict(id=k,status=state,reviewed=reason,remaining=remaining[k]) for k,(state,reason) in scope.items()]
        data=dict(schema=1,track=track,candidate_id=candidate,architectures=sorted(arches),gates=gates)
        write(track+'-checklist.json',data)
        report=policy.evaluate(data,dest,track,candidate)
        write(track+'-admission.json',report)
        print(track,report['admission'],len(report['blockers']))

if __name__=='__main__': main()
