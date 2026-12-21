"""Build an R6 installation template from a reviewed parent template and one signed update.

Slot A receives the update's own root image, so its boot record is the signature the
release already has. Slot B stays empty and unbootable. Run as root in a Linux builder.
"""
import argparse, hashlib, os, shutil, struct, subprocess, tempfile
from pathlib import Path

MIB = 1 << 20
SIZE, BOOT, A, B, STATE = 2756 * MIB, 130 * MIB, 194 * MIB, 1218 * MIB, 2242 * MIB
MAGIC, RECORD = b'ZUNOSLOTRECORD1\n', 65536
CONSOLE = {'amd64': 'ttyS0', 'arm64': 'ttyAMA0'}


def need(ok, why):
    if not ok:
        raise SystemExit('R6_TEMPLATE refused: ' + why)


def run(*a, **kw):
    return subprocess.run([str(x) for x in a], check=True, **kw)


def seal(cms):
    need(0 < len(cms) <= RECORD - 64, 'signature size')
    head = MAGIC + struct.pack('<I', len(cms)) + bytes(12)
    body = cms.ljust(RECORD - 64, b'\0')
    return head + hashlib.sha256(head + body).digest() + body


def signature(bundle):
    with bundle.open('rb') as f:
        end = f.seek(-8, os.SEEK_END)
        n = int.from_bytes(f.read(8), 'big')
        need(0 < n <= RECORD - 64 and n < end, 'bundle footer')
        f.seek(end - n)
        return f.read(n)


def grub_config(source, arch):
    s = source.replace('@CONSOLE@', CONSOLE[arch])
    need(s.count('zuno.m9=1') == 1, 'GRUB kernel line')
    s = s.replace('zuno.m9=1', 'zuno.m9=1 zuno.m12=1 systemd.gpt_auto=0')
    if arch == 'arm64':  # EFI firmware owns the console there
        s = '\n'.join(l.replace(' console serial', ' console') for l in s.split('\n') if not l.startswith('serial '))
    return s


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('arch', choices=CONSOLE)
    for n in ('parent', 'bundle', 'leaf', 'output'):
        p.add_argument(n, type=Path)
    a = p.parse_args()
    repo = Path(__file__).resolve().parents[2]
    need(os.geteuid() == 0 and not a.output.exists() and a.parent.stat().st_size == SIZE, 'inputs')
    with a.parent.open('rb') as f:
        f.seek(524288)
        need(f.read(64).startswith(f'ZUNO_INSTALL_M12 arch={a.arch}\n'.encode()), 'parent architecture')
    cms = signature(a.bundle)
    with tempfile.TemporaryDirectory(dir=a.output.resolve().parent) as t:
        t = Path(t)
        (t / 'cms').write_bytes(cms)
        run('openssl', 'cms', '-verify', '-binary', '-inform', 'DER', '-in', t / 'cms', '-certfile', a.leaf,
            '-nointern', '-noverify', '-out', t / 'manifest', stderr=subprocess.DEVNULL)
        text = (t / 'manifest').read_text()
        field = dict(l.split('=', 1) for l in text.splitlines() if '=' in l)
        need(field['compatible'] == f'zunoos-managed-alpha-{a.arch}-update', 'bundle architecture')
        work = t / 'template.img'
        run('cp', '--sparse=always', a.parent, work)
        with work.open('r+b') as disk:
            for start in (A, B):  # Leave nothing of the parent's systems behind.
                run('fallocate', '-p', '-o', start, '-l', 1024 * MIB, work)
            root = subprocess.Popen(['unsquashfs', '-q', '-n', '-cat', str(a.bundle), 'rootfs.squashfs'], stdout=subprocess.PIPE)
            h, n = hashlib.sha256(), 0
            disk.seek(A)
            while block := root.stdout.read(4 * MIB):
                h.update(block); n += len(block)
                need(n <= 1024 * MIB, 'root size')
                disk.write(block)
            need(root.wait() == 0 and h.hexdigest() == field['sha256'] and n == int(field['size']), 'root digest')
            disk.flush(); os.fsync(disk.fileno())
        m = t / 'boot'
        m.mkdir()
        run('mount', '-t', 'ext2', '-o', f'loop,offset={BOOT},sizelimit={64 * MIB}', work, m)
        try:
            for name in ('zuno-guard-kernel', 'zuno-guard-initrd'):
                (m / name).unlink(missing_ok=True)
            (m / 'slots').mkdir()
            # Both files own all their blocks from the start. Updates only rewrite them.
            for name, data in (('A.rec', seal(cms)), ('B.rec', b'\xff' * RECORD)):
                f = m / 'slots' / name
                f.write_bytes(data); f.chmod(0o600)
            (m / 'grub/grub.cfg').write_text(grub_config((repo / 'config/updates/grub.cfg').read_text(), a.arch))
            env = m / 'grub/grubenv'
            run('grub-editenv', env, 'create')
            run('grub-editenv', env, 'set', 'ORDER=A B', 'A_OK=1', 'A_TRY=0', 'B_OK=0', 'B_TRY=0', 'STATE_SCHEMA=1')
            free = shutil.disk_usage(m).free
        finally:
            run('umount', m)
        with work.open('rb') as f, (t / 'fs').open('wb') as out:
            f.seek(BOOT); out.write(f.read(64 * MIB))
        run('e2fsck', '-fn', t / 'fs', stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        with work.open('rb') as f:
            digest = hashlib.file_digest(f, 'sha256').hexdigest()
        os.rename(work, a.output)
    print(f"R6_TEMPLATE arch={a.arch} version={field['version']} sha256={digest} boot_free_mib={free / MIB:.1f}")


if __name__ == '__main__':
    main()
