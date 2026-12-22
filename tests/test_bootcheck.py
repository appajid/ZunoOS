"""Host tests for zuno-bootcheck with throwaway keys. No device or root needed."""
import hashlib, os, struct, subprocess, sys, tempfile, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
MAGIC = b'ZUNOSLOTRECORD1\n'
SIZE = 65536


def run(*args, **kw):
    return subprocess.run([str(a) for a in args], capture_output=True, **kw)


def openssl(*args, **kw):
    p = run('openssl', *args, **kw)
    if p.returncode:
        raise RuntimeError(p.stderr.decode())
    return p.stdout


def manifest(root, arch='amd64', version='1.3.20', **change):
    v = {'compatible': f'zunoos-{arch}', 'sha': hashlib.sha256(root).hexdigest(),
         'size': len(root), 'extra': '', 'kind': 'verity', **change}
    return (f"[update]\ncompatible={v['compatible']}\nversion={version}\n\n[bundle]\nformat={v['kind']}\n"
            f"verity-hash={'1'*64}\nverity-salt={'2'*64}\nverity-size=4096\n\n[image.rootfs]\n"
            f"sha256={v['sha']}\nsize={v['size']}\nfilename=rootfs.squashfs\n{v['extra']}").encode()


def seal(cms, length=None):
    head = MAGIC + struct.pack('<I', len(cms) if length is None else length) + bytes(12)
    body = cms.ljust(SIZE - 64, b'\0')
    return head + hashlib.sha256(head + body).digest() + body


class Bootcheck(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        t = cls.t = Path(cls.tmp.name)
        cls.tool = t / 'bootcheck'
        p = run('sh', HERE / 'bootcheck/build.sh', 'amd64', cls.tool, '-DZUNO_BOOTCHECK_TEST')
        assert p.returncode == 0, p.stderr.decode()
        for who, bits in (('leaf', 4096), ('other', 4096), ('weak', 2048)):
            openssl('req', '-x509', '-newkey', f'rsa:{bits}', '-nodes', '-keyout', t / f'{who}.key', '-out',
                    t / f'{who}.pem', '-subj', f'/CN={who}', '-days', '1')

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(dir=self.t))
        (self.d / 'slots').mkdir()
        (self.d / 'dev').mkdir()
        self.root = {'A': os.urandom(3 << 20), 'B': os.urandom((1 << 20) + 4096)}
        for s, r in self.root.items():
            (self.d / 'slots' / f'{s}.rec').write_bytes(bytes(SIZE))
            (self.d / 'dev' / s).write_bytes(r + bytes(1 << 20))
            self.put(s, self.sign(manifest(r)))

    def sign(self, text, who='leaf', md='sha256', attached=True):
        return openssl('cms', '-sign', '-binary', *(['-nodetach'] if attached else []), '-outform', 'DER', '-md', md,
                       '-signer', self.t / f'{who}.pem', '-inkey', self.t / f'{who}.key', input=text)

    def put(self, slot, cms, **kw):
        (self.d / 'slots' / f'{slot}.rec').write_bytes(seal(cms, **kw))

    def call(self, *args, leaf='leaf'):
        env = dict(os.environ, ZUNO_TEST_BOOT=str(self.d), ZUNO_TEST_DEVICES=str(self.d / 'dev'),
                   ZUNO_TEST_LEAF=str(self.t / f'{leaf}.pem'))
        p = run(self.tool, *args, env=env)
        return p.returncode, (p.stdout + p.stderr).decode()

    def refused(self, reason, *args, **kw):
        code, text = self.call(*(args or ('verify-slot', 'B')), **kw)
        self.assertEqual((code, text.strip()), (2, f'ZUNO_ROOT REFUSED reason={reason}'))

    def bundle(self, cms):
        p = self.d / 'u.raucb'
        p.write_bytes(os.urandom(8192) + cms + struct.pack('>Q', len(cms)))
        return p

    def test_accepts_both_slots(self):
        for s in 'AB':
            code, text = self.call('verify-slot', s)
            self.assertEqual(code, 0, text)
            self.assertIn(f'SLOT_VERIFIED slot={s} version=1.3.20', text)

    def test_padding_after_payload_is_ignored(self):
        with open(self.d / 'dev/B', 'r+b') as f:
            f.seek(len(self.root['B']))
            f.write(b'x')
        self.assertEqual(self.call('verify-slot', 'B')[0], 0)

    def test_every_payload_region_is_covered(self):
        n = len(self.root['B'])
        for at in (0, 1 << 20, n - 1):
            with open(self.d / 'dev/B', 'r+b') as f:
                f.seek(at); b = f.read(1)[0]; f.seek(at); f.write(bytes([b ^ 1]))
            self.refused('payload-digest')
            with open(self.d / 'dev/B', 'r+b') as f:
                f.seek(at); f.write(bytes([b]))
        self.assertEqual(self.call('verify-slot', 'B')[0], 0)

    def test_records_cannot_be_swapped(self):
        a, b = (self.d / 'slots/A.rec').read_bytes(), (self.d / 'slots/B.rec').read_bytes()
        (self.d / 'slots/B.rec').write_bytes(a)
        self.refused('device-too-small')  # A's image is larger than B's test device
        (self.d / 'slots/A.rec').write_bytes(b)
        self.refused('payload-digest', 'verify-slot', 'A')

    def test_record_damage(self):
        p = self.d / 'slots/B.rec'
        good = p.read_bytes()
        p.write_bytes(bytes(SIZE)); self.refused('record-empty-or-unknown')
        p.write_bytes(good[:-1]); self.refused('record-file')
        p.write_bytes(b''); self.refused('record-file')
        # A cut during the in-place rewrite leaves a mix of old and new sectors.
        self.put('B', self.sign(manifest(self.root['A'], version='1.3.21')))
        new = p.read_bytes()
        for cut in (512, 1024, 1536, 2048):
            p.write_bytes(new[:cut] + good[cut:]); self.refused('record-checksum')
        for at in (16, 25, 40, 64, 900, SIZE - 1):
            b = bytearray(good); b[at] ^= 1; p.write_bytes(b)
            self.assertEqual(self.call('verify-slot', 'B')[0], 2, at)
        p.unlink(); self.refused('record-missing')
        p.symlink_to(self.d / 'slots/A.rec'); self.refused('record-missing')

    def test_lengths(self):
        c = self.sign(manifest(self.root['B']))
        for n, why in ((0, 'record-length'), (SIZE, 'record-length'), (len(c) - 1, 'record-signature-format'),
                       (len(c) + 1, 'record-signature-format')):
            self.put('B', c, length=n); self.refused(why)

    def test_signers(self):
        good = manifest(self.root['B'])
        self.put('B', self.sign(good, 'other')); self.refused('record-signature')
        self.put('B', self.sign(good, md='sha512')); self.refused('record-digest-algorithm')
        self.put('B', self.sign(good, attached=False)); self.refused('record-signature-format')
        c = bytearray(self.sign(good)); c[c.index(b'1.3.20') + 5] ^= 1
        self.put('B', bytes(c)); self.refused('record-signature')
        self.put('B', b'\x30\x03\x02\x01\x01'); self.assertEqual(self.call('verify-slot', 'B')[0], 2)
        self.put('B', self.sign(good, 'weak')); self.refused('leaf-key', leaf='weak')
        self.put('B', self.sign(good)); self.refused('leaf-missing', leaf='absent')

    def test_manifest_policy(self):
        r = self.root['B']
        cases = [
            (manifest(r, arch='arm64'), 'architecture-or-channel'),
            (manifest(r, compatible='zunoos-managed-alpha-amd64-update'), 'architecture-or-channel'),
            (manifest(r, kind='plain'), 'manifest-kind'),
            (manifest(r, extra='hooks=post-install\n'), 'manifest-field-set'),
            (manifest(r, extra='size=4096\n'), 'manifest-field-set'),
            (manifest(r, extra='[hooks]\nfilename=x\n'), 'manifest-field-set'),
            (manifest(r).replace(b'version=1.3.20\n', b''), 'manifest-field-set'),
            (manifest(r, version='1.3;id'), 'manifest-version'), (manifest(r, version='Dev'), 'manifest-version'),
            (manifest(r, size='0'), 'manifest-image'), (manifest(r, size='01048576'), 'manifest-image'),
            (manifest(r, size='4097'), 'manifest-image'), (manifest(r, size=str((3 << 30) + 4096)), 'manifest-image'),
            (manifest(r, size=str(3 << 30)), 'device-too-small'),
            (manifest(r, sha='A' * 64), 'manifest-image'), (manifest(r, sha='1' * 63), 'manifest-image'),
            (manifest(r) + b'a\x01=b\n', 'manifest-characters'), (manifest(r) + b'a\0b\n', 'manifest-size'),
            (b'x=1\n' + manifest(r), 'manifest-entry'), (b'', 'manifest-size'), (manifest(r) + b'\n' * 5000, 'manifest-size'),
        ]
        for text, why in cases:
            with self.subTest(why=why, text=text[-60:]):
                self.put('B', self.sign(text)); self.refused(why)

    def test_expired_and_future_clock(self):
        for clock in ('@1000', '@4000000000'):
            p = run('faketime', clock, 'true') if run('which', 'faketime').returncode == 0 else None
            if p is None:
                self.skipTest('faketime not installed; covered by the guest clock test')
            env = dict(os.environ, ZUNO_TEST_BOOT=str(self.d), ZUNO_TEST_DEVICES=str(self.d / 'dev'),
                       ZUNO_TEST_LEAF=str(self.t / 'leaf.pem'))
            p = run('faketime', clock, self.tool, 'verify-slot', 'B', env=env)
            self.assertEqual(p.returncode, 0, p.stderr)

    def test_write_record(self):
        a = (self.d / 'slots/A.rec').read_bytes()
        ino = os.stat(self.d / 'slots/B.rec').st_ino
        r = os.urandom(8192)
        code, text = self.call('write-record', 'B', self.bundle(self.sign(manifest(r, version='1.3.21'))))
        self.assertEqual(code, 0, text)
        self.assertIn('RECORD_WRITTEN slot=B version=1.3.21', text)
        self.refused('payload-digest')  # old payload no longer matches
        (self.d / 'dev/B').write_bytes(r)
        self.assertEqual(self.call('verify-slot', 'B')[0], 0)
        self.assertEqual((self.d / 'slots/A.rec').read_bytes(), a)
        self.assertEqual(os.stat(self.d / 'slots/B.rec').st_ino, ino)

    def test_bad_bundle_changes_nothing(self):
        before = (self.d / 'slots/B.rec').read_bytes()
        good = manifest(self.root['B'])
        for cms, why in ((self.sign(good, 'other'), 'record-signature'), (self.sign(manifest(self.root['B'], arch='arm64')),
                         'architecture-or-channel')):
            self.refused(why, 'write-record', 'B', self.bundle(cms))
        p = self.d / 'short'; p.write_bytes(b'\0' * 7 + b'\xff'); self.refused('bundle-read', 'write-record', 'B', p)
        p.write_bytes(b'\0' * 9 + b'\xff' * 8); self.refused('bundle-signature', 'write-record', 'B', p)
        self.assertEqual((self.d / 'slots/B.rec').read_bytes(), before)

    def test_repair_record(self):
        good = (self.d / 'slots/B.rec').read_bytes()
        b = self.bundle(self.sign(manifest(self.root['B'])))
        def repair(bundle=b, device='B'):
            return ('repair-record', 'B', bundle, self.d, self.d / 'dev' / device)
        for damage in (lambda p: p.unlink(), lambda p: p.write_bytes(b''), lambda p: p.write_bytes(bytes(SIZE)),
                       lambda p: p.write_bytes(good + b'x')):
            damage(self.d / 'slots/B.rec')
            code, text = self.call(*repair())
            self.assertEqual(code, 0, text)
            self.assertIn('RECORD_REPAIRED slot=B version=1.3.20', text)
            self.assertEqual(self.call('verify-slot', 'B')[0], 0)
        # It must never bless a system that differs from the signed one.
        before = (self.d / 'slots/B.rec').read_bytes()
        self.refused('payload-digest', *repair(device='A'))
        c = self.bundle(self.sign(manifest(self.root['B']), 'other'))
        self.refused('record-signature', *repair(c))
        self.assertEqual((self.d / 'slots/B.rec').read_bytes(), before)

    def test_arguments(self):
        self.refused('slot-argument', 'verify-slot', 'C')
        self.refused('slot-argument', 'verify-slot', '../A')
        self.assertEqual(self.call()[0], 64)


if __name__ == '__main__':
    unittest.main()
