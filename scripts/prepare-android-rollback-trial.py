"""Start a new failed B trial with the candidate launcher built into recovery slot A."""
import argparse
from pathlib import Path
from android_systemui_candidate import candidate_dir
import runpy
import subprocess
import tempfile

ROOT=Path(__file__).resolve().parents[1]
shared=runpy.run_path(str(ROOT/'scripts/test-dual-note-fallback.py'))
target=shared['folder'].with_name('android-startup-after-rollback-r1')/'revision-2'


def trial(arch, patched=False):
    target_dir = (candidate_dir(shared['folder'].parent)
                  if patched else target)
    work=target_dir/'embedded-trials'/arch
    work.mkdir(parents=True,exist_ok=True)
    disk=work/'install.qcow2'
    if disk.exists(): raise FileExistsError(disk)
    parent=(shared['folder']/arch/'install.qcow2').resolve(strict=True)
    payload=target_dir/arch/'candidate/root.squashfs'
    assert shared['sha'](payload)==(payload.parent/'root.sha256').read_text().split()[0]
    subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',parent,disk],check=True)
    disk.chmod(0o600)
    source=shared['W']['original']/arch/'baseline.raw'
    with tempfile.TemporaryDirectory() as temp:
        runpy.run_path(str(ROOT/'scripts/run-rc2-version.py'))['write_root_slot'](source,payload,disk,Path(temp),'A')
    boot=shared['run']
    boot.__globals__['folder']=work.parent
    boot(arch,'failure',1)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('arch',choices=('amd64','arm64'))
    parser.add_argument('--patched', action='store_true')
    trial(**vars(parser.parse_args()))
