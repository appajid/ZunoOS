"""Check inadequate ext4 space through both native installer entry points."""
import runpy
import subprocess
import sys
import tempfile
from pathlib import Path

scripts=Path(__file__).resolve().parent
s=runpy.run_path(str(scripts/'storage-profile-rescue.py'))


def check(arch,attempt):
    path=s['bulk']/f'{arch}-rescue-r2.qcow2'
    log=s['reports']/f'{arch}-preflight-{attempt}.log'
    with tempfile.TemporaryDirectory(dir=s['bulk']) as temp:
        tmp=Path(temp)
        disk=tmp/'limited.qcow2'
        subprocess.run(['qemu-img','create','-q','-f','qcow2',disk,'3500M'],check=True)
        q=s['Guest'](arch,path,log,tmp,s['disk_args'](disk,'qcow2','space-test'),readonly=True,image_format='qcow2',prioritize_os_disk=True)
        try:
            s['prompt'](q)
            q.send("cat >/run/check.sh <<'END_TEST'\n"+(scripts/'test-storage-space.sh').read_text()+"END_TEST")
            s['check'](q,'sh /run/check.sh')
            q.shutdown('poweroff -f')
        finally:q.close()
    if b'STORAGE_SMALL_DESTINATION_REFUSED' not in log.read_bytes():raise RuntimeError(log)

if __name__=='__main__':
    check(*sys.argv[1:])
