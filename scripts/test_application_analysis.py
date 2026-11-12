#!/usr/bin/env python3
"""Reject plausible false-positive M5 evidence using a real guest pilot fixture."""
import re,unittest
from pathlib import Path
from test_application import validate,normalize,REPO
class EvidenceTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.raw=normalize((REPO/'evidence/m5-development/arm64-pilot3.serial.log').read_text())
 def test_control(self):self.assertEqual(validate(self.raw,'arm64')['grants'],2)
 def reject(self,old,new):
  self.assertIn(old,self.raw)
  with self.assertRaises((ValueError,TypeError,AttributeError,IndexError)):validate(self.raw.replace(old,new,1),'arm64')
 def test_architecture(self):self.reject('M5_GUEST arch=aarch64','M5_GUEST arch=x86_64')
 def test_fsck(self):self.reject('zunoos-root: clean','unchecked-root')
 def test_error(self):self.reject('M5_INPUT_BEGIN','M5_ERROR test')
 def test_frame_order(self):
  bad=re.sub(r'ZUNO_M5 FRAME mono=[\d.]+','ZUNO_M5 FRAME mono=99999',self.raw,count=1)
  with self.assertRaises(ValueError):validate(bad,'arm64')
 def test_missing_sample(self):self.reject('M5_SAMPLE_BEGIN=1','M5_MISSING_BEGIN=1')
 def test_duplicate_sample(self):
  block=re.search(r'M5_SAMPLE_BEGIN=1.*?M5_SAMPLE_END=1',self.raw,re.S)[0]
  with self.assertRaises(ValueError):validate(self.raw+'\n'+block,'arm64')
 def test_budget(self):
  bad=re.sub(r'(M5_SAMPLE_BEGIN=1.*?^MemAvailable:)\s+\d+ kB',r'\g<1> 1 kB',self.raw,count=1,flags=re.S|re.M)
  with self.assertRaises(ValueError):validate(bad,'arm64')
 def test_identity(self):self.reject('Uid:\t993\t993\t993\t993','Uid:\t0\t0\t0\t0')
 def test_threads(self):self.reject('Threads:\t1','Threads:\t2')
 def test_pss(self):
  bad=re.sub(r'(M5_PROCESS phase=idle role=zuno-app.*?^Pss:)\s+\d+ kB',r'\g<1> 999999 kB',self.raw,count=1,flags=re.S|re.M)
  with self.assertRaises(ValueError):validate(bad,'arm64')
 def test_denied_role(self):self.reject('M5_PROBE_DENIED uid=994 request=OPEN 1','M5_PROBE_DENIED uid=993 request=OPEN 1')
 def test_approval_spoof(self):self.reject('M5_PROBE_DENIED uid=993 request=SELECT welcome.txt','M5_PROBE_ALLOWED uid=993 request=SELECT welcome.txt')
 def test_outside_selection(self):self.reject('M5_PROBE_DENIED uid=996 request=SELECT private.txt','M5_PROBE_ALLOWED uid=996 request=SELECT private.txt')
 def test_lifecycle_denial(self):self.reject('M5_LIFECYCLE_DENIED uid=994','M5_LIFECYCLE_ALLOWED uid=994')
 def test_manifest_permission(self):self.reject('M5_CONTRACT_REJECTED permission','M5_CONTRACT_ACCEPTED permission')
 def test_manifest_symlink(self):self.reject('M5_CONTRACT_REJECTED symlink','M5_CONTRACT_ACCEPTED symlink')
 def test_digest(self):self.reject('M5_CONTRACT_REJECTED digest','M5_CONTRACT_ACCEPTED digest')
 def test_readonly(self):self.reject('readonly=1 fd_closed=1','readonly=0 fd_closed=1')
 def test_fd_close(self):self.reject('M5_DOCUMENT_FDS_CLOSED phase=warm','M5_DOCUMENT_FDS_OPEN phase=warm')
 def test_outside_denial(self):self.reject('OUTSIDE_DENIED path=/var/lib/zuno-documents/private.txt','OUTSIDE_ALLOWED path=/var/lib/zuno-documents/private.txt')
 def test_cancel(self):self.reject('M5_PORTAL_CANCEL','M5_PORTAL_ACCEPTED')
 def test_no_grant(self):self.reject('ZUNO_M5 NO_GRANT','ZUNO_M5 UNEXPECTED_GRANT')
 def test_revoke(self):self.reject('M5_PORTAL_REVOKED client-exit','M5_PORTAL_RETAINED client-exit')
 def test_cleanup(self):self.reject('M5_CYCLE n=2','M5_CYCLE n=4')
 def test_persistence(self):self.reject('ZUNO_M5 RESTORE opened=1 grant=none','ZUNO_M5 RESTORE opened=0 grant=none')
 def test_final_read(self):self.reject('FILE_READ opened=2','FILE_READ opened=3')
 def test_logout(self):self.reject('M5_LOGOUT_CHECK_END','M5_LOGOUT_MISSING')
 def test_failed_units(self):self.reject('M5_FAILED_UNITS_BEGIN','M5_FAILED_UNITS_BEGIN\nfailed.service loaded failed')
 def test_buffers(self):self.reject('buffers=2','buffers=3')
if __name__=='__main__':unittest.main()
