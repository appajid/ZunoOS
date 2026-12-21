"""Negative release-admission regressions; all fixture claims are artificial."""
import copy,json,tempfile,unittest
from pathlib import Path
from release_readiness import CORE,required,evaluate,sha
class AdmissionTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.base=Path(self.tmp.name)
  self.data={'schema':1,'candidate_id':'fixture','track':'qemu-alpha','architectures':['amd64','arm64'],'gates':[]}
  for g in sorted(CORE|{'physical-amd64','physical-arm64','alpha-feedback'}):
   p=self.base/(g+'.json');p.write_text(json.dumps({'candidate_id':'fixture','gate':g,'result':'verified','architectures':['amd64','arm64'],'synthetic':False}))
   self.data['gates'].append({'id':g,'status':'passed','proof':{'path':p.name,'sha256':sha(p)}})
 def run_check(self):return evaluate(self.data,self.base,'qemu-alpha','fixture')
 def test_consistent_fixture_only_eligible_for_review(self):
  r=self.run_check();self.assertEqual(r['admission'],'eligible-for-review');self.assertFalse(r['production_approval'])
 def test_pending_bounded_failed_do_not_pass(self):
  for status in ['pending','bounded','failed']:
   with self.subTest(status=status):self.data['gates'][0]['status']=status;self.assertEqual(self.run_check()['admission'],'blocked')
 def test_missing_duplicate_unknown_gate(self):
  for mutate in [lambda a:a.pop(),lambda a:a.append(copy.deepcopy(a[0])),lambda a:a[0].update(id='unknown')]:
   data=copy.deepcopy(self.data);mutate(data['gates'])
   with self.assertRaises(ValueError):evaluate(data,self.base,'qemu-alpha','fixture')
 def test_malformed_input(self):
  for data in [[],None,{'schema':1,'candidate_id':'fixture','track':'qemu-alpha','architectures':[{}]},self.data|{'gates':[None]}]:
   with self.subTest(data=data),self.assertRaises(ValueError):evaluate(data,self.base,'qemu-alpha','fixture')
 def test_invalid_status(self):
  self.data['gates'][0]['status']='waived'
  with self.assertRaises(ValueError):self.run_check()
 def test_stale_candidate_and_bad_architecture(self):
  with self.assertRaises(ValueError):evaluate(self.data,self.base,'qemu-alpha','other')
  self.data['architectures']=['riscv64']
  with self.assertRaises(ValueError):self.run_check()
 def test_wrong_track_binding(self):
  self.data['track']='dual-beta'
  with self.assertRaises(ValueError):self.run_check()
 def test_invalid_track(self):
  with self.assertRaises(ValueError):evaluate(self.data,self.base,'public','fixture')
 def test_missing_or_tampered_proof(self):
  g=next(g for g in self.data['gates'] if g['id']=='baseline');p=self.base/g['proof']['path'];p.write_text('{}');self.assertEqual(self.run_check()['admission'],'blocked');p.unlink();self.assertEqual(self.run_check()['admission'],'blocked')
 def test_wrong_binding_result_coverage_or_synthetic(self):
  g=next(g for g in self.data['gates'] if g['id']=='baseline');p=self.base/g['proof']['path'];original=json.loads(p.read_text())
  for patch in [{'candidate_id':'old'},{'gate':'other'},{'result':'failed'},{'architectures':['amd64']},{'synthetic':True},{'synthetic':None},{'architectures':[{}]}]:
   with self.subTest(patch=patch):
    p.write_text(json.dumps(original|patch));g['proof']['sha256']=sha(p);self.assertEqual(self.run_check()['admission'],'blocked')
 def test_traversal_and_symlink_escape(self):
  g=next(g for g in self.data['gates'] if g['id']=='baseline');g['proof']['path']='../outside';self.assertEqual(self.run_check()['admission'],'blocked')
  link=self.base/'escape';link.symlink_to(self.base.parent);g['proof']['path']='escape/outside';self.assertEqual(self.run_check()['admission'],'blocked')
 def test_hardware_and_feedback_required_for_beta(self):
  self.assertNotIn('physical-arm64',required('x86-beta'));self.assertIn('physical-arm64',required('dual-beta'))
  self.data['architectures']=['amd64'];self.data['track']='x86-beta'
  for g in self.data['gates']:
   if g['id'] in {'physical-amd64','alpha-feedback'}:g['status']='pending'
  self.assertEqual(evaluate(self.data,self.base,'x86-beta','fixture')['admission'],'blocked')
 def test_beta_requires_both_app_families_per_architecture(self):
  self.data['track']='dual-beta'
  gate=next(g for g in self.data['gates'] if g['id']=='compatibility-scope')
  path=self.base/gate['proof']['path']; proof=json.loads(path.read_text())
  def blocked():
   path.write_text(json.dumps(proof)); gate['proof']['sha256']=sha(path)
   return 'compatibility-scope' in [b['gate'] for b in evaluate(self.data,self.base,'dual-beta','fixture')['blockers']]
  self.assertTrue(blocked())
  runs=[]; proof['app_runs']=runs
  for arch in ('amd64','arm64'):
   for family in ('windows','android'):
    self.assertTrue(blocked())
    log=self.base/(arch+'-'+family+'.log'); log.write_text('fixture')
    runs.append({'architecture':arch,'family':family,'app':'example','version':'1','abi':arch,
                 'checks':dict.fromkeys(('install','launch','persist','reopen','remove'),True),
                 'evidence':{'path':log.name,'sha256':sha(log)}})
  self.assertFalse(blocked())
  runs[-1]['checks']['launch']=False; self.assertTrue(blocked())
  runs[-1]['checks']['launch']=True; log.write_text('changed'); self.assertTrue(blocked())
if __name__=='__main__':unittest.main(verbosity=2)
