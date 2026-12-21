import unittest
from f17_check_log import classify,validate
class Guard(unittest.TestCase):
    def setUp(self):
        self.good='F17_UNMOUNTED_READONLY\n'+''.join(f'Pass {n}: check\n' for n in range(1,6))+'C2ROOT: 1049/81920 files (2.4% non-contiguous), 166699/327680 blocks\nF17_OFFLINE_END rc=0\nFilesystem state: clean\nF17_RO_UNMOUNTED_AFTER\nF17_DONE=0\nreboot: Power down\n'
        self.boot='ZunoOS independent rescue\nBegin: Will now check root file system ... fsck.ext4 -a -C0 /dev/vda3\nOperation not permitted while trying to open /dev/vda3\nfsck exited with status code 8\nWarning: File system check failed but did not detect errors'
    def test_exact_warning_is_never_clean(self):
        self.assertEqual(classify(self.boot)['boot_check'],'incomplete')
    def test_device_change(self):
        with self.assertRaises(ValueError):classify(self.boot.replace('vda3','vdb6'))
    def test_new_disk_error(self):
        with self.assertRaises(ValueError):classify(self.boot+'\nBuffer I/O error')
    def test_all_passes(self):validate(self.good)
    def test_exit_only(self):
        with self.assertRaises(ValueError):validate('F17_DONE=0')
    def test_missing_pass(self):
        with self.assertRaises(ValueError):validate(self.good.replace('Pass 3:',''))
    def test_nonzero(self):
        with self.assertRaises(ValueError):validate(self.good.replace('rc=0','rc=8'))
    def test_dirty(self):
        with self.assertRaises(ValueError):validate(self.good.replace('clean','clean with errors'))
    def test_incomplete_journal(self):
        with self.assertRaises(ValueError):validate(self.good.replace('Pass 3:', 'Pass 3: skipping journal recovery'))
    def test_bad_count_with_zero_exit(self):
        with self.assertRaises(ValueError):validate(self.good.replace('C2ROOT:', 'Free inodes count wrong (12, counted=13).\nFix? no\nC2ROOT:'))
    def test_wrong_label(self):
        with self.assertRaises(ValueError):validate(self.good.replace('C2ROOT','other'))
if __name__=='__main__':unittest.main()
