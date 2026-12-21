"""Guard the slot A packaging step against a silently inherited updater."""
from pathlib import Path
import hashlib, subprocess, tempfile, unittest


class UpdaterInstall(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.dest = self.root / "usr/lib/zunoos/zuno-update"
        self.dest.parent.mkdir(parents=True)
        self.dest.write_bytes(b"original")
        self.binary = self.root / "compiled"
        self.binary.write_bytes(b"replacement")

    def invoke(self):
        return subprocess.run(["sh", Path(__file__).with_name("install-slot-updater.sh"),
                               self.root, self.binary], capture_output=True, text=True)

    def test_packaged_worker_matches_build(self):
        run = self.invoke()
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(self.dest.read_bytes(), self.binary.read_bytes())
        self.assertEqual(self.dest.stat().st_mode & 0o777, 0o755)
        self.assertIn(hashlib.sha256(self.binary.read_bytes()).hexdigest(), run.stdout)

    def test_missing_build_rejected(self):
        self.binary = self.root / "absent"
        self.assertNotEqual(self.invoke().returncode, 0)
        self.assertEqual(self.dest.read_bytes(), b"original")

    def test_linked_binary_refused(self):
        link = self.root / "linked"
        link.symlink_to(self.binary)
        self.binary = link
        self.assertNotEqual(self.invoke().returncode, 0)
        self.assertEqual(self.dest.read_bytes(), b"original")

    def test_linked_destination_refused(self):
        original = self.dest.rename(self.root / "other")
        self.dest.symlink_to(original)
        self.assertNotEqual(self.invoke().returncode, 0)
        self.assertTrue(self.dest.is_symlink())
        self.assertEqual(original.read_bytes(), b"original")
