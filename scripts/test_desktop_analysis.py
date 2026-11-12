#!/usr/bin/env python3
import re,unittest
from test_desktop import REPO,normalize,validate
from audit_desktop import no_helper
class EvidenceTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.raw=(REPO/'evidence/m6-development/arm64-pilot1.serial.log').read_text();cls.text=normalize(cls.raw)
 def reject(self,old,new):
  self.assertIn(old,self.raw)
  with self.assertRaises((ValueError,AttributeError,TypeError,IndexError)):validate(self.raw.replace(old,new,1),'arm64')
 def test_control(self):self.assertEqual(validate(self.raw,'arm64')['settings_writes'],2)
 def test_architecture(self):self.reject('M6_GUEST arch=aarch64','M6_GUEST arch=x86_64')
 def test_fsck(self):self.reject('zunoos-root: clean','unchecked-root')
 def test_guest_error(self):self.reject('M6_INPUT_BEGIN','M6_ERROR injected')
 def test_frame_order(self):
  bad=re.sub(r'ZUNO_M6 FRAME mono=[\d.]+','ZUNO_M6 FRAME mono=99999',self.raw,count=1)
  with self.assertRaises(ValueError):validate(bad,'arm64')
 def test_missing_sample(self):self.reject('M6_SAMPLE_BEGIN=1','M6_MISSING_BEGIN=1')
 def test_duplicate_sample(self):
  b=re.search(r'M6_SAMPLE_BEGIN=1.*?M6_SAMPLE_END=1',self.raw,re.S)[0]
  with self.assertRaises(ValueError):validate(self.raw+'\n'+b,'arm64')
 def test_memory_budget(self):
  bad=re.sub(r'(M6_SAMPLE_BEGIN=1.*?MemAvailable:)\s+\d+ kB',r'\g<1> 1 kB',self.raw,count=1,flags=re.S)
  with self.assertRaises(ValueError):validate(bad,'arm64')
 def test_identity(self):self.reject('Uid:\t996\t996\t996\t996','Uid:\t0\t0\t0\t0')
 def test_threads(self):self.reject('Threads:\t1','Threads:\t2')
 def test_pss(self):
  bad=re.sub(r'(M6_PROCESS phase=idle role=zuno-shell.*?Pss:)\s+\d+ kB',r'\g<1> 999999 kB',self.raw,count=1,flags=re.S)
  with self.assertRaises(ValueError):validate(bad,'arm64')
 def test_process_coverage(self):self.reject('M6_PROCESS phase=idle role=zuno-shell','M6_PROCESS phase=warm role=zuno-shell')
 def test_launcher_denial(self):self.reject('M5_PROBE_DENIED uid=993 request=LAUNCH 1','M5_PROBE_ALLOWED uid=993 request=LAUNCH 1')
 def test_stop_denial(self):self.reject('M5_PROBE_DENIED uid=994 request=STOP 1','M5_PROBE_ALLOWED uid=994 request=STOP 1')
 def test_version_denial(self):self.reject('M5_PROBE_DENIED uid=996 request=LAUNCH 2','M5_PROBE_ALLOWED uid=996 request=LAUNCH 2')
 def test_shell_role(self):self.reject('M6_SHELL_ROLE_DENIED uid=996','M6_SHELL_ROLE_ALLOWED uid=996')
 def test_maximize(self):self.reject('action=maximize','action=unsupported')
 def test_restore(self):self.reject('action=restore','action=unsupported')
 def test_minimize(self):self.reject('action=minimize','action=unsupported')
 def test_move(self):self.reject('action=move','action=unsupported')
 def test_resize(self):self.reject('action=resize','action=unsupported')
 def test_state_revision(self):self.reject('revision=3 reduced_motion=1 commits=1','revision=2 reduced_motion=1 commits=1')
 def test_final_state(self):self.reject('revision=4 reduced_motion=0 commits=1','revision=4 reduced_motion=1 commits=1')
 def test_independent_read(self):self.reject('revision=4 reduced_motion=0\n','revision=4 reduced_motion=1\n')
 def test_document_mode(self):self.reject('readonly=1 fd_closed=1','readonly=0 fd_closed=1')
 def test_document_denial(self):self.reject('OUTSIDE_DENIED path=/var/lib/zuno-documents/private.txt','OUTSIDE_ALLOWED path=/var/lib/zuno-documents/private.txt')
 def test_fd_close(self):self.reject('M6_DOCUMENT_FDS_CLOSED phase=warm','M6_DOCUMENT_FDS_OPEN phase=warm')
 def test_logout(self):self.reject('source=pointer','source=unknown')
 def test_failed_units(self):self.reject('M6_FAILED_UNITS_BEGIN','M6_FAILED_UNITS_BEGIN\nfailed.service loaded failed')
 def test_buffers(self):self.reject('buffers=2','buffers=5')
class HelperPolicyTests(unittest.TestCase):
 def test_disabled(self):no_helper("launching '/usr/lib/zunoos/zuno-shell'")
 def test_unwanted_helper(self):
  with self.assertRaises(ValueError):no_helper("launching '/usr/libexec/weston-keyboard'")
if __name__=='__main__':unittest.main()
