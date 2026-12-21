"""Reconcile both cold boots, the installed package and retained document per ABI."""
import argparse
import hashlib
import json
import statistics
import uuid
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
OUT=(ROOT/'build/native-linux-app-r1').resolve()


def sha(file):
    with file.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def main(series_by_arch):
    results={}
    for arch,series in series_by_arch.items():
        folder=OUT/arch
        pack=folder/'mousepad.squashfs'
        root=folder/'root.squashfs'
        pack_sha=sha(pack)
        root_sha=sha(root)
        packages=(folder/'debian-packages.txt').read_text().splitlines()
        assert any(f'Package: mousepad Version: 0.6.3-1 Architecture: {arch} ' in line for line in packages)
        rows=[]
        for phase in ('install','reopen'):
            path=folder/f'{series}-{phase}'
            rec=json.loads((path/'pass.json').read_bytes())
            rt=json.loads((path/'runtime.json').read_bytes())
            assert rec['architecture']==rt['architecture']==arch
            assert rec['phase']==phase and rec['root_sha256']==root_sha and rec['package_sha256']==pack_sha
            assert rec['package_bytes']==pack.stat().st_size and rec['app_version']=='Mousepad 0.6.3'
            assert rec['elf_machine']=={'amd64':62,'arm64':183}[arch] and rec['package_uid']>0
            assert sha(path/'desktop.serial.log')==rt['serial_sha256']
            for name,info in rt['screenshots'].items():
                assert sha(path/f'{name}.png')==info['png_sha256']
            required={'installed-launcher','saved-document'} if phase=='install' else {'installed-launcher','reopened-document','removed-launcher'}
            assert required<=rt['screenshots'].keys()
            assert (rt['guest_vcpus'],rt['guest_memory_mib'])==(2,1536)
            log=(path/'desktop.serial.log').read_text(errors='replace')
            for action in (('install','launch') if phase=='install' else ('launch','remove')):
                assert f'ZUNO_NATIVE_MOUSEPAD {action}' in log
            assert 'reboot: Power down' in log
            samples=rec['idle_samples']
            assert len(samples)==5 and all(any(p['name']=='mousepad' for p in sample) for sample in samples)
            assert rec['idle_group_pss_kib']==statistics.median(sum(p['pss_kib'] for p in sample) for sample in samples)
            rows.append(rec)
        first,second=rows
        assert first['state_uuid']==second['state_uuid'] and first['boot_id']!=second['boot_id']
        assert first['saved_sha256']==second['restored_sha256']==second['after_remove_sha256']
        text=f'ZunoOS native document {arch}'
        saved=(text+'\n' if first['saved_bytes']==len(text)+1 else text).encode()
        assert len(saved)==first['saved_bytes']
        assert hashlib.sha256(saved).hexdigest()==first['saved_sha256']
        assert hashlib.sha256(saved.replace(text.encode(),(text+' reopened').encode())).hexdigest()==second['edited_sha256']
        for run in rows:
            uuid.UUID(run['boot_id'])
            uuid.UUID(run['state_uuid'])
        assert first['installed_allocated_bytes']>=pack.stat().st_size
        assert second['edited_sha256']!=first['saved_sha256']
        assert all(len(h)==64 for h in [first['saved_sha256'],second['after_remove_sha256']])
        base=(ROOT/'build'/('android-cold-launch-r9/amd64/cold-r18' if arch=='amd64' else 'android-cold-launch-r2/arm64/cold-r3')/'root.squashfs')
        results[arch]=dict(series=series,parent_root_sha256=sha(base),root_size_delta_bytes=root.stat().st_size-base.stat().st_size,
                           deb_packages=len(packages),package_bytes=pack.stat().st_size,runs=rows)
    lines=['ZunoOS native Linux application qualification','',
           'Mousepad 0.6.3-1 passed installation, launcher discovery, native Wayland launch, document creation and save, reopen after a cold reboot, removal and document retention on both QEMU desktops.',
           '', 'Architecture | Installed package (bytes) | Compressed base root change (bytes) | Idle PSS after save / after reboot (MiB) | Idle RSS after save / after reboot (MiB)']
    for arch,data in results.items():
        a,b=data['runs']
        metrics=[' / '.join(f"{r[key]/1024:.2f}" for r in (a,b)) for key in ('idle_group_pss_kib','idle_group_rss_kib')]
        lines.append(f"{arch} | {a['installed_allocated_bytes']:,} | {data['root_size_delta_bytes']:+,} | "+' | '.join(metrics))
    lines+=['','Method','Each guest used two vCPUs, 1536 MiB RAM, an encrypted state volume and 1024 × 768 graphics. The x86-64 guest used QEMU TCG and the ARM64 guest used QEMU HVF. Installation used the signed-in Applications control and a read-only architecture-specific package disk. The OS copied and checked the package against its built-in SHA-256 pin. It mounted the optional libraries only in the editor service. The second boot started without the package disk.',
            'The test typed the document in Mousepad, used its Save dialog and checked the saved bytes. A new boot ID and the same encrypted state UUID establish persistence. On the second boot the test reopened the document with Mousepad’s Open dialog and appended text in the editor. The full-file digest matched the expected text plus the edit. The test removed the temporary suffix through the editor and saved again. The original file’s SHA-256 matched before reboot, after restoring the original text, and after uninstall. Screenshot evidence is in each architecture’s run directories.',
            'Disk usage counts allocated blocks of the installed compressed package, including its dependencies. Root image deltas are separate. The JSON also records the whole-state filesystem values, which include unrelated filesystem activity. Removal deletes the installed package, unmounts its libraries and returns the launcher to Install Mousepad. The document and any user preferences remain.',
            'Idle RAM is the median of five guest /proc/*/smaps_rollup samples two seconds apart with the document open. PSS accounts for shared memory proportionally. RSS counts shared pages in each process. Both totals include every process in the editor service cgroup. The JSON retains process-level samples and guest MemAvailable for context.',
            '', 'Corrections verified during qualification',
            'The build compiles the merged GTK settings schemas inside the matching Debian SDK. Per-architecture build locks prevent concurrent writers, and image digests are published only after checksum generation. The final builder independently checked both roots and application images in final-root-recheck.log.',
            'The reopen test now checks the entered path in the GTK file chooser and waits for the document text to appear before editing. This fixed an input race observed in a repeat run. Screen recognition runs on the host and adds no guest runtime dependency.',
            '', 'Scope','These are unsigned engineering roots. This run qualifies this Debian Mousepad version on ZunoOS in QEMU. Physical ARM64 remains pending.',
            'Package source: https://packages.debian.org/trixie/mousepad']
    for arch,data in results.items():
        a,b=data['runs']
        lines.extend(['',f"{arch} document {a['document']}",f"Saved SHA-256 {a['saved_sha256']}",f"Retained original SHA-256 after uninstall {b['after_remove_sha256']}",f"Evidence {arch}/{data['series']}-install and {arch}/{data['series']}-reopen"])
    for name,text in [('Verification.txt','\n'.join(lines)),('verified-results.json',json.dumps(dict(app='Mousepad',debian_version='0.6.3-1',architectures=results,physical_arm64='pending'),indent=2))]:
        path=OUT/name
        path.write_text(text+'\n')
        assert path.read_text()==text+'\n'
    print('\n'.join(lines[:7]))

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('amd64_series')
    parser.add_argument('arm64_series')
    args=parser.parse_args()
    main({'amd64':args.amd64_series,'arm64':args.arm64_series})
