"""Verify single-account session continuity on the confirmed signed retry disk."""
import argparse
import json
import os
from pathlib import Path
import re
import runpy
import subprocess

scripts = Path(__file__).resolve().parent
retry = runpy.run_path(str(scripts/'retry-clean-package-1313.py'))
session = runpy.run_path(str(scripts/'check-1312-r2-session.py'))
release, package, require, read, sha = (retry[k] for k in ('release','package','require','read','sha'))
reports = release['evidence']/'session'
disks = package.parent/'ZunoOS-1313-r1-session'


version = '1.3.13'
report_date = '9 December 2026'


def test(arch):
    index, cms = package/'release-index.json', package/'release-index.cms'
    require(sha(index)==retry['clean']['index_pin'] and sha(cms)==retry['clean']['cms_pin'], 'Reviewed package')
    r = release['r']
    r['verify']['check_index_bytes'](r['openssl'],index.read_bytes(),cms.read_bytes(),release['trust'],release['enrollment'])
    inventory = package/'inventory/source-inventory.json'
    require(sha(inventory)==read(index)['source_inventory_sha256'], 'Authenticated source inventory')
    document = read(index)
    require(document['version']==version and document['candidate']==release['candidate'], 'Signed release identity')
    spec = read(inventory)['architectures'][arch]
    confirmed = read(retry['evidence']/arch/'result.json')
    parent = retry['bulk']/arch/'retry-B.qcow2'
    require(confirmed['arch']==arch and confirmed['after_retry']==version+' B' and confirmed['index_sha256']==sha(index) and
            confirmed['root_readback']['prefix_sha256']==spec['root_sha256'] and not parent.stat().st_mode & 0o222,
            'Frozen, confirmed retry source')
    directory = disks/arch
    directory.mkdir(parents=True)
    (reports/arch).mkdir(parents=True)
    keys = read(scripts.parent/'config/c2-credentials.local.json')[arch]
    session['desktop']['exercise'](arch,'desktop','lifecycle',str(parent.with_suffix('')),'reboot',location=(disks,reports),
            expected_slot='B',expected_version=version,workflow=session['graphical_session'](keys,version))
    out = reports/arch/'lifecycle'
    trace = (out/'boot.log').read_text()
    require(re.findall(r'GRUB_SELECT slot=([AB])',trace)==['B'] and 'HEALTH_FAILED' not in trace,'Unexpected boot')
    processes = re.findall(r'start-weston\[(\d+)\]: ZUNO_M8 LOGIN_ACTIVE',trace)
    require(len(processes)==3 and processes[0]==processes[1] and processes[2]!=processes[1],
            'Expected the original desktop on unlock and a new desktop after logout')
    require(trace.count('ZUNO_M8 AUTH_DENIED')==2,'Expected two authentication refusals')
    pos=0
    for event in [f'HEALTHY slot=B version={version}','LOGIN_ACTIVE','LOCK_MAPPED','AUTH_DENIED','LOGIN_ACTIVE',
                  'SESSION_LOGOUT','CLEANUP_COMPLETE restart=1','GREETER_FRAME','AUTH_DENIED','LOGIN_ACTIVE',
                  'SYSTEM_SNAPSHOT valid=1','reboot: Power down']:
        pos=trace.index(event,pos)+len(event)
    if version=='1.3.16':
        require(trace.count('ZUNO_M8 LOGIN_ACTIVE')==3 and
                not any(err in trace for err in ('reboot: Restarting system','Kernel panic','Oops:', 'oom-kill',
                       'EXT4-fs error','SQUASHFS error','fsck exited with status code 8','INSTALL_WORKER_BEGIN')),
                'Unexpected session restart, storage fault or installation')
        overlay=directory/'lifecycle.qcow2'
        info=json.loads(subprocess.check_output(['qemu-img','info','--output=json',overlay]))
        require(Path(info['full-backing-filename']).resolve()==parent and not overlay.stat().st_mode & 0o222,
                'Expected a frozen child of the signed retry')
        subprocess.run(['qemu-img','check','-q','-f','qcow2',overlay],check=True)
    print(arch,'session, refusal, cleanup and relogin checks passed',flush=True)
    actual = retry['rollback']['trial']['hash_root'](directory/'lifecycle.qcow2',directory,spec['root_bytes'],'B')
    require(actual==confirmed['root_readback'] and actual['prefix_sha256']==spec['root_sha256'], 'Slot B readback')
    release['write'](out/'result.json',dict(architecture=arch,version=version,slot='B',index_sha256=sha(index),
        source=str(parent),desktop_pids=processes,denied_passwords=2,root_readback=actual))
    print(arch,'signed payload and full partition matched',flush=True)


def summarize():
    lines=[f'ZunoOS Managed Alpha {version} | Graphical session after a recovered update',report_date,'']
    for arch in release['arches']:
        result=read(reports/arch/'lifecycle/result.json')
        require(result['architecture']==arch and result['version']==version and result['slot']=='B' and result['denied_passwords']==2,arch)
        lines += [arch+' QEMU — PASS. Cold boot, login, lock, incorrect unlock refused, correct unlock, logout cleanup, incorrect greeter login refused, fresh login, and graphical shutdown.',
                  'Signed B payload SHA-256  '+result['root_readback']['prefix_sha256'],'']
    lines += [f'The guests booted disposable children of the confirmed slot B disks from the signed desktop update retry. Each guest retained the same desktop process on unlock and started a new one after logout. System details showed {version} on slot B after fresh login. The installed payload matched the signed inventory, and the full B partition matched the readback from the preceding retry.',
              'Scope: ordinary single-account sessions on x86-64 BIOS/TCG and ARM64 UEFI/HVF in QEMU. Physical ARM64 testing and overall Beta admission remain pending.',
              '', 'Index SHA-256  '+retry['clean']['index_pin'],'Bulk virtual disks  '+str(disks)]
    if version=='1.3.16':
        lines.extend(['Public CMS SHA-256  '+retry['clean']['cms_pin'],''])
        for arch in release['arches']:
            result=read(reports/arch/'lifecycle/result.json')
            require(result['index_sha256']==retry['clean']['index_pin'] and
                    result['root_readback']==read(retry['evidence']/arch/'result.json')['root_readback'],arch)
            for label in ('locked-refusal','greeter-refusal'):
                base=reports/arch/'lifecycle'/label
                require(base.with_suffix('.png').stat().st_size>0 and
                        'password rejected. try again.' in base.with_suffix('.txt').read_text().lower(),
                        'Missing visible refusal on '+arch+' '+label)
            lines.append(arch+' desktop process IDs at login, unlock and fresh login  '+', '.join(result['desktop_pids']))
            lines.append(arch+' full B SHA-256  '+result['root_readback']['partition_sha256'])
        lines.extend(['All four refusal screens displayed “Password rejected. Try again.”',
                      'Both disposable disks passed qemu-img checks. No repeat provisioning or hardware testing.',
                      'The earlier ARM64 provisioning refusal and historical x86-64 panic remain open.'])
    (reports/'Verified-results.txt').write_text('\n'.join(lines)+'\n')
    sums=reports/'Evidence-SHA256SUMS'
    files=sorted(p for p in reports.rglob('*') if p.is_file() and p!=sums)
    sums.write_text(''.join(f'{sha(p)}  {p.relative_to(reports)}\n' for p in files))
    subprocess.run(['shasum','-a','256','--quiet','-c',sums.name],cwd=reports,check=True)
    print(len(files),'evidence files verified')


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase',choices=(*release['arches'],'summarize'))
    parser.add_argument('--version',choices=('1.3.13','1.3.14','1.3.16'),default='1.3.13')
    args=parser.parse_args()
    version,phase=args.version,args.phase
    if version=='1.3.14':
        clean,release,package,_,_=retry['rollback']['clean_1314_paths']()
        retry={**retry,'clean':clean,'evidence':release['evidence']/'clean-picker-retry',
               'bulk':package.parent/'ZunoOS-1314-r1-clean-picker-retry'}
        reports=release['evidence']/'session'
        disks=package.parent/'ZunoOS-1314-r1-session'
        report_date='11 December 2026'
    if version=='1.3.16':
        clean,release,package,_,_=retry['rollback']['clean_1316_paths']()
        retry={**retry,'clean':clean,'evidence':release['evidence']/'clean-picker-retry',
               'bulk':package.parent/'ZunoOS-1316-r1-clean-picker-retry'}
        reports=release['evidence']/'session'
        disks=package.parent/'ZunoOS-1316-r1-session'
        report_date='13 December 2026'
        require(not any(d.is_symlink() for d in (reports,disks,retry['evidence'],retry['bulk'])), 'Session storage')
        require(sha(retry['evidence']/'Evidence-SHA256SUMS')==
                '498d4fd664c966d6fc9f061d5ee4a65d212f41e06050ae3206a5d90acd59bebb','Updated B receipt')
        subprocess.run(['shasum','-a','256','--quiet','-c','Evidence-SHA256SUMS'],cwd=retry['evidence'],check=True)
    if phase=='summarize':
        summarize()
    else:
        test(phase)
