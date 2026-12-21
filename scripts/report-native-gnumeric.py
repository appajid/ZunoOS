"""Reconcile the native office application lifecycle and footprint measurements against the guest evidence."""
import argparse
import json
import runpy
import statistics
from pathlib import Path

test=runpy.run_path(str(Path(__file__).with_name('test-native-gnumeric.py')))
out=test['out']
sha=test['sha']


def report(app='gnumeric'):
    sheet=app=='gnumeric'
    name='Gnumeric' if sheet else 'AbiWord'
    label='workbook' if sheet else 'document'
    digest=label+'_sha256'
    out=test['build']/f'native-{app}-r1'
    results={}
    lines=[f'ZunoOS native application qualification | {name}','',
           'Architecture | Installed disk MiB | Idle PSS after save / reopen MiB | Idle RSS after save / reopen MiB | Document bytes']
    for arch in ('amd64','arm64'):
        folder=out/arch
        packages=(folder/'debian-packages.txt').read_text().splitlines()
        version=next(row.split()[3] for row in packages if row.startswith(f'Package: {app} Version:'))
        runs=[]
        for phase in ('install','reopen'):
            evidence=(folder/f'r1-{phase}.json').resolve(strict=True).parent
            r=json.loads((evidence/'receipt.json').read_bytes())
            rt=json.loads((evidence/'runtime.json').read_bytes())
            assert phase==r['phase'] and arch==rt['architecture']==r['architecture']
            assert (rt['guest_vcpus'],rt['guest_memory_mib'])==(2,1536)
            assert sha(folder/'root.squashfs')==r['root_sha256']
            assert sha(folder/f'{app}.squashfs')==r['package_sha256']
            serial=evidence/'desktop.serial.log'
            assert sha(serial)==rt['serial_sha256']
            markers=['launch','remove'] if phase=='reopen' else ['install','launch']
            log=serial.read_text(errors='replace')
            offset=0
            for action in markers:
                mark=f'ZUNO_NATIVE_{app.upper()} '+action
                offset=log.index(mark,offset)+len(mark)
            shot=('reopened-' if phase=='reopen' else 'saved-')+label
            assert sha(evidence/(shot+'.png'))==rt['screenshots'][shot]['png_sha256']
            words=('4321','budget') if sheet else ('travel','cedar','forest')
            assert all(word in r['screen_text'] for word in words)
            assert r['elf_machine']=={'amd64':62,'arm64':183}[arch]
            assert len(r['idle_samples'])==5
            for key in ('pss','rss'):
                samples=[sum(p[key+'_kib'] for p in sample) for sample in r['idle_samples']]
                assert statistics.median(samples)==r['idle_group_'+key+'_kib']
            assert all(any(p['name']==app for p in sample) for sample in r['idle_samples'])
            r['evidence']=str(evidence.relative_to(out))
            runs.append(r)
        first,second=runs
        assert first['boot_id']!=second['boot_id'] and first['state_uuid']==second['state_uuid']
        assert first['document']==second['document'] and first[digest]==second[digest]==second['after_remove_sha256']
        assert first['installed_allocated_bytes']>= (folder/f'{app}.squashfs').stat().st_size
        ram=[' / '.join(f"{r['idle_group_'+key+'_kib']/1024:.2f}" for r in runs) for key in ('pss','rss')]
        lines.append(f"{arch} | {first['installed_allocated_bytes']/1048576:.2f} | "+' | '.join(ram)+f" | {first['document_bytes']}")
        results[arch]=dict(version=version,package_count=len(packages),runs=runs)
    if sheet:
        lines+=['','Passed on both QEMU architectures. Each guest installed and launched the optional package through Applications. Gnumeric saved a native workbook containing Budget, 3200, 1121 and the formula =A2+A3. The displayed result was 4321. After shutdown, a new guest boot without installation media reopened the original workbook. The test checked the saved cells, formula, displayed result and SHA-256. After removal, the application service was inactive, its package and mount were absent, and the workbook still matched the original bytes.',
            '', 'Disk counts allocated bytes for the installed compressed package and its required dependencies. Idle RAM is the median of five service process-group samples two seconds apart with the workbook open. PSS apportions shared memory. RSS counts resident pages per process. Each guest had two vCPUs and 1536 MiB RAM.',
            '', 'Scope is the native workbook workflow on unsigned engineering roots derived from the signed ZunoOS 1.3.4 candidate. Physical ARM64 testing pending.']
    else:
        lines+=['','Each architecture passed install, launch, save, reopen after a full shutdown and uninstall via ZunoOS Applications. AbiWord saved a native .abw file with a bold “Travel log” heading and a plain “Cedar forest” paragraph. Both texts were visible after reopening. The QA harness parsed the saved XML to check both paragraphs and their formatting. The document on encrypted user storage matched its original SHA-256 after reboot and again after application removal.',
                '', 'Each cold boot used two vCPUs and 1536 MiB of guest RAM. The second boot used the same writable state without the installation medium. After uninstall the app service was inactive, the extension unmounted and the installed package absent.',
                '', 'Disk is the allocated size of the optional compressed application and dependencies. Idle PSS and RSS cover the application service process group with the document open. Each value is the median of five samples taken two seconds apart. PSS apportions shared pages. RSS can count shared pages more than once.',
                '', 'Tested on unsigned engineering roots derived from the signed ZunoOS 1.3.5 candidate. Physical ARM64 testing pending.']
    failed=out/'amd64/r1-install-1/failure.png'
    if not sheet and failed.exists() and results['amd64']['runs'][0]['evidence']!='amd64/r1-install-1':
        lines+=['', 'The initial x86-64 automation sent keystrokes before the document window was ready. The failure screenshot shows a truncated heading. The corrected test waited for the editor toolbar before typing and reran on a fresh overlay. Only successful complete runs contribute measurements.']
    for arch,result in results.items():
        r=result['runs'][0]
        lines+=['',arch+'  Debian '+name+' '+result['version'],r['document']+'  SHA-256 '+r[digest]]
    (out/'Verification.txt').write_text('\n'.join(lines)+'\n')
    (out/'verified-results.json').write_text(json.dumps(dict(app=name,architectures=results,physical_arm64='pending'),indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app",choices=("gnumeric","abiword"),default="gnumeric")
    report(parser.parse_args().app)
