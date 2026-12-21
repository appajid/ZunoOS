"""Cross-check the installer acceptance evidence from the two powered-off guests."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

root=Path(__file__).resolve().parents[1]
out=(root/'build/guided-7zip-r1').resolve()
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('install');p.add_argument('reboot')
args=p.parse_args()
def sha(path):
    with path.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def load(path): return json.loads(path.read_bytes())
def backing(path): return Path(json.loads(subprocess.check_output(['qemu-img','info','--output=json',path]))['full-backing-filename']).resolve()
candidate=out/'amd64/root.squashfs'
stock=(root/'build/android-systemui-after-rollback-r1/patched-r2/amd64/candidate/root.squashfs').resolve()
locked=load(root/'config/windows/app.lock.json')
assert sha(out/'fixtures/7z2606-x64.exe')==locked['sha256']
assert backing(out/(args.reboot+'.qcow2'))==(out/(args.install+'.qcow2')).resolve()
received=[]
for label in [args.install,args.reboot]:
    folder=out/label
    d=load(folder/'pass.json'); run=load(folder/'runtime.json')
    assert d['root_sha256']==sha(candidate) and d['installer_sha256']==locked['sha256']
    assert sha(folder/'desktop.serial.log')==run['serial_sha256']
    assert '7zFM.exe' in d['process'] and '992' in d['process']
    assert all((folder/(k+'.png')).is_file() for k in ['application-launcher','7zip-file-manager'])
    trace=(folder/'desktop.serial.log').read_text(errors='replace')
    if d['phase']=='install':
        for marker in ['ZUNO_GUIDED UNSUPPORTED','ZUNO_GUIDED CONFIRMED','ZUNO_WINDOWS INSTALLED','ZUNO_GUIDED INSTALLED']:
            assert marker in trace
        assert trace.count('ZUNO_GUIDED REVIEW')==2 and trace.count('ZUNO_GUIDED CONFIRMED')==1
        assert trace.count('ZUNO_GUIDED FILE_CLICK count=2')>=3
    else:
        assert 'ZUNO_GUIDED CONFIRMED' not in trace and 'ZUNO_WINDOWS INSTALLED' not in trace
    assert trace.index('ZUNO_GUIDED ICON')<trace.index('ZUNO_WINDOWS LAUNCH')
    received.append(dict(phase=d['phase'],directory=label,serial_sha256=run['serial_sha256'],app_sha256=d['app_sha256'],guest_ram_mib=run['guest_memory_mib'],qemu=run['qemu_version']))
assert received[0]['app_sha256']==received[1]['app_sha256']
record=dict(result='pass',app='7-Zip '+locked['version']+' x64',installer_sha256=locked['sha256'],candidate_root_sha256=sha(candidate),root_size_bytes=candidate.stat().st_size,root_delta_bytes=candidate.stat().st_size-stock.stat().st_size,boots=received,windows_guest_required=False,physical_arm64='pending')
(out/'verified-results.json').write_text(json.dumps(record,indent=2)+'\n')
(out/'Verification.txt').write_text(f"""ZunoOS guided Windows installer | x86-64 QEMU
7-Zip {locked['version']} x64 | engineering candidate

Files rejected a modified installer of the same size. Double-clicking the pinned EXE opened the review screen. Returning to Files left no staged installer or installed app. A second double-click and Install handed the selected bytes to a dedicated unprivileged Wine service. Its private copy matched the pinned SHA-256. The installer ran offline without a Windows guest or Windows product key.

After successful installation the test removed the source EXE. A pointer click on the 7-Zip icon in Applications opened 7-Zip File Manager. The guest verified that 7zFM.exe ran as UID 992 with the Wine Wayland driver loaded. On a second boot from that installation, Applications rediscovered the icon and File Manager opened with the same executable hash. See {args.install} and {args.reboot} for screenshots, boot receipts and raw logs.

The failed pilot in install-3 captured a queued systemd job that still reported inactive while its runtime mounted. The final build checks the pending job and retains the staged file until installation succeeds. The following install-4 pilot reached Wine initialization and exposed a missing MinGW zlib DLL in the new profile. The corrected installer provisions that open-source dependency from the verified Wine pack before initializing the profile. Earlier pointer pilots are retained separately.

Installer SHA-256 {locked['sha256']}
Installed 7zFM.exe SHA-256 {received[0]['app_sha256']}
ZunoOS root SHA-256 {record['candidate_root_sha256']}
Compressed root {record['root_size_bytes']:,} bytes ({record['root_delta_bytes']:+,} vs the preceding x86-64 desktop engineering root). Reuses the existing optional Wine pack.
Scope is the pinned 7-Zip installer on x86-64 QEMU. Physical ARM64 testing remains pending.
""")
print(out/'Verification.txt')
