"""Reconcile saved game state, per-process samples and media hashes from the two boots."""
import argparse
import hashlib
import json
import statistics
import runpy
from pathlib import Path

build=(Path(__file__).resolve().parents[1]/'build').resolve()
out=build/'native-net-r1'


def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def main(amd64,arm64):
    board=runpy.run_path(str(Path(__file__).with_name('test-native-net.py')))['board']
    results={}
    lines=['ZunoOS native Linux app qualification | Net','',
           'Net is the standalone network puzzle from Debian’s sgt-puzzles package. The optional package includes the native Net executable, its desktop assets and dependencies. The tested engineering roots extend the Mousepad-capable 1.3.3 images.',
           '', 'ABI | Installed disk (MiB) | Idle PSS after save / reopen (MiB) | Idle RSS after save / reopen (MiB) | Retained file (bytes)']
    for arch,series in [('amd64',amd64),('arm64',arm64)]:
        folder=out/arch
        packages=(folder/'debian-packages.txt').read_text().splitlines()
        version=next(s.split()[3] for s in packages if s.startswith('Package: sgt-puzzles Version:') and 'Architecture: '+arch in s)
        previous_root=build/'mousepad-ab-r1'/arch/'root.squashfs'
        pack=folder/'net.squashfs'
        rows=[]
        for phase in ('install','reopen'):
            p=folder/f'{series}-{phase}'
            r=json.loads((p/'receipt.json').read_bytes())
            rt=json.loads((p/'runtime.json').read_bytes())
            assert (r['phase'],r['architecture'],rt['architecture'])==(phase,arch,arch)
            assert r['package_sha256']==sha(pack) and r['root_sha256']==sha(folder/'root.squashfs')
            assert (rt['guest_vcpus'],rt['guest_memory_mib'])==(2,1536)
            assert r['elf_machine']=={'amd64':62,'arm64':183}[arch]
            assert len(r['idle_samples'])==5
            for field in ('rss','pss'):
                sums=[sum(proc[field+'_kib'] for proc in sample) for sample in r['idle_samples']]
                assert r['idle_group_'+field+'_kib']==statistics.median(sums)
            assert all(any(proc['name']=='sgt-net' for proc in sample) for sample in r['idle_samples'])
            log=p/'desktop.serial.log'
            assert sha(log)==rt['serial_sha256']
            text=log.read_text(errors='replace')
            for action in (('install','launch') if phase=='install' else ('launch','remove')):
                assert 'ZUNO_NATIVE_NET '+action in text
            for name in (('saved-game','installed-launcher') if phase=='install' else ('reopened-game','removed-launcher')):
                assert sha(p/(name+'.png'))==rt['screenshots'][name]['png_sha256']
            rows.append(r)
        a,b=rows
        assert a['boot_id']!=b['boot_id'] and a['state_uuid']==b['state_uuid']
        assert a['saved_sha256']==b['reopened_sha256']==b['after_remove_sha256']
        original_grid=board(folder/f'{series}-install/launched.png')[2]
        saved_grid=board(folder/f'{series}-install/saved-game.png')[2]
        assert len(saved_grid)==100 and original_grid!=saved_grid
        assert board(folder/f'{series}-reopen/launched.png')[2]!=saved_grid
        assert saved_grid==board(folder/f'{series}-reopen/reopened-game.png')[2]==b['loaded_board_edges']
        assert any(tag=='MOVE' for tag,value in a['puzzle_state'])
        assert a['installed_allocated_bytes']>=pack.stat().st_size
        root_delta=(folder/'root.squashfs').stat().st_size-previous_root.stat().st_size
        results[arch]=dict(series=series,package_version=version,optional_package_bytes=pack.stat().st_size,
            deb_packages=len(packages),root_size_delta_bytes=root_delta,runs=rows)
        mem=[' / '.join(f"{r[key]/1024:.2f}" for r in rows) for key in ('idle_group_pss_kib','idle_group_rss_kib')]
        lines.append(f"{arch} | {a['installed_allocated_bytes']/1048576:.2f} | "+' | '.join(mem)+f" | {a['saved_bytes']}")
    lines+=['','Both architectures passed. From Applications, the test installed and opened Net, made a move and saved the game in the user’s persistent home. The guests powered off. A fresh boot on the same encrypted state volume started without installer media. Net opened the original save through its Load dialog. All 100 directional tile connections on the reopened 5×5 board matched the board at save time. The test confirmed the move had changed the original board and that the new game shown before loading was different. After uninstall, the original file still matched its initial SHA-256.',
            '', 'Disk usage counts allocated blocks for the installed compressed package, including libraries. Idle RAM uses the median of five process-group samples two seconds apart with the board open. PSS apportions shared pages and RSS counts them in each process. The JSON includes whole-state storage snapshots, guest available memory and per-process samples. Each guest used two vCPUs, 1536 MiB RAM and native Wayland.',
            '', 'Evidence']
    for arch,res in results.items():
        a=res['runs'][0]
        lines+=[f"{arch}  Debian sgt-puzzles {res['package_version']}  |  root image delta {res['root_size_delta_bytes']:+,} bytes",
                a['document']+'  SHA-256 '+a['saved_sha256'],f"{arch}/{res['series']}-install and {arch}/{res['series']}-reopen"]
    lines+=['','Scope: Net on QEMU x86-64 and ARM64 engineering images. Physical ARM64 testing pending.',
            'Source package: https://packages.debian.org/trixie/sgt-puzzles']
    for name,body in [('Verification.txt','\n'.join(lines)),('verified-results.json',json.dumps(dict(app='Net',architectures=results,physical_arm64='pending'),indent=2))]:
        f=out/name
        f.write_text(body+'\n')
        assert f.read_text()==body+'\n'
    print('\n'.join(lines[4:7]))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('amd64')
    parser.add_argument('arm64')
    main(**vars(parser.parse_args()))
