#!/usr/bin/env python3
import base64,re,unittest,zipfile
from test_windows import REPO,validate,normalize,dialog_visible
class EvidenceTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.raw=(REPO/'evidence/m7/run1.serial.log').read_text()
 def reject(self,old,new):
  self.assertIn(old,self.raw)
  with self.assertRaises((ValueError,AttributeError,IndexError)):validate(self.raw.replace(old,new,1))
 def test_positive(self):self.assertGreater(validate(self.raw)['archive_bytes'],52)
 def test_architecture(self):self.reject('M7_GUEST arch=x86_64','M7_GUEST arch=aarch64')
 def test_fsck(self):self.reject('zunoos-root: clean','unchecked-root')
 def test_guest_error(self):self.reject('M7_WORKFLOW_END','M7_ERROR injected')
 def test_missing_sample(self):self.reject('M7_SAMPLE_BEGIN=1','M7_SAMPLE_MISSING=1')
 def test_duplicate_sample(self):
  t=normalize(self.raw);b=re.search(r'M7_SAMPLE_BEGIN=1.*?M7_SAMPLE_END=1',t,re.S)[0]
  with self.assertRaises(ValueError):validate(self.raw+'\n'+b)
 def test_ram_budget(self):
  bad=re.sub(r'MemAvailable:\s+\d+ kB','MemAvailable: 1 kB',self.raw,count=1)
  with self.assertRaises(ValueError):validate(bad)
 def test_ram_interval(self):
  bad=re.sub(r'M7_SAMPLE_BEGIN=2 uptime=[\d.]+','M7_SAMPLE_BEGIN=2 uptime=1',self.raw,count=1)
  with self.assertRaises(ValueError):validate(bad)
 def test_pss_budget(self):
  bad=re.sub(r'(M7_COMPAT_PSS phase=warm processes=\d+ kib=)\d+',r'\g<1>999999',self.raw)
  with self.assertRaises(ValueError):validate(bad)
 def test_process_cleanup(self):self.reject('M7_COMPAT_PSS phase=recovery processes=0 kib=0','M7_COMPAT_PSS phase=recovery processes=1 kib=100')
 def test_uninstall(self):self.reject('M7_UNINSTALLED uptime=','M7_NOT_UNINSTALLED uptime=')
 def test_registry(self):self.reject('M7_UNINSTALL_REGISTRY_ABSENT','M7_REGISTRY_REMAINS')
 def test_launch_denial(self):self.reject('M7_REMOVED_APP_LAUNCH_DENIED','M7_REMOVED_APP_LAUNCHED')
 def test_user_data(self):self.reject('M7_USER_DATA_PRESERVED archive_sha256=','M7_USER_DATA_LOST archive_sha256=')
 def test_prefix_reset(self):self.reject('M7_PREFIX_RESET_OK','M7_PREFIX_REMAINS')
 def test_privileges(self):
  t=normalize(self.raw);self.assertIn('NoNewPrivs:',t)
  bad=re.sub(r'NoNewPrivs:\s+1','NoNewPrivs: 0',self.raw,count=1)
  with self.assertRaises(ValueError):validate(bad)
 def test_wayland(self):self.reject('M7_NATIVE_WAYLAND pid=','M7_NO_WAYLAND pid=')
 def test_isolation(self):self.reject('M7_NAMESPACE_ISOLATION_OK','M7_SHARED_NAMESPACES')
 def test_pe_machine(self):self.reject('hex=504500006486','hex=504500004c01')
 def test_damaged_zip(self):
  t=normalize(self.raw);m=re.search(r'M7_ARCHIVE_BASE64_BEGIN\s*([A-Za-z0-9+/=\s]+)M7_ARCHIVE_BASE64_END',t);data=bytearray(base64.b64decode(m[1]));data[45]^=1
  # Replace the complete normalized artifact block to avoid journal-prefix bytes.
  bad=t[:m.start(1)]+base64.b64encode(data).decode()+'\n'+t[m.end(1):]
  with self.assertRaises((ValueError,zipfile.BadZipFile)):validate(bad)
 def test_dialog_palette(self):self.assertTrue(dialog_visible(REPO/'evidence/m7/run1-add-dialog.png'))
 def test_no_dialog(self):self.assertFalse(dialog_visible(REPO/'evidence/m7/run1-windows.png'))
if __name__=='__main__':unittest.main()
