import re,unittest
from test_native import REPO,normalize,validate

class NativeAcceptanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw=(REPO/'evidence/m4-development/arm64-pilot2.serial.log').read_text()
        cls.text=normalize(cls.raw)
        cls.control=validate(cls.text,'arm64')
    def reject(self,text):
        with self.assertRaises(ValueError): validate(text,'arm64')
    def replace(self,old,new):
        self.assertIn(old,self.text);self.reject(self.text.replace(old,new))
    def test_real_control(self): self.assertEqual(self.control['gui_commits'],22)
    def test_console_prefixes(self):self.assertEqual(validate(self.raw,'arm64'),self.control)
    def test_wrong_architecture(self):self.replace('arch=aarch64','arch=x86_64')
    def test_missing_authorization_check(self):self.replace('name=unique-name-bypass-denied ok=1','name=missing ok=1')
    def test_truncated_latency(self):self.replace('M4_LATENCY n=1000','M4_LATENCY n=1001')
    def test_false_latency_summary(self):
        s=re.sub(r'p95_us=(\d+)',lambda m:'p95_us='+str(int(m[1])+1),self.text);self.reject(s)
    def test_service_stress_growth(self):
        s=re.sub(r'M4_SERVICE_POST_STRESS_PSS_KIB=(\d+)',lambda m:'M4_SERVICE_POST_STRESS_PSS_KIB='+str(int(m[1])+4096),self.text);self.reject(s)
    def test_root_service(self):
        uid=self.control['processes']['idle:zuno-platform']['uid'];self.replace('Uid:\t'+str(uid),'Uid:\t0')
    def test_shared_identity(self):
        a=self.control['processes']['idle:zuno-platform']['uid'];b=self.control['processes']['idle:zuno-settings']['uid'];self.replace('Uid:\t'+str(a),'Uid:\t'+str(b))
    def test_root_test_caller(self):self.replace('mode=basic uid=996','mode=basic uid=0')
    def test_wrong_negative_identity(self):self.replace('mode=denied uid=994','mode=denied uid=995')
    def test_no_service_restart(self):
        old=self.control['processes']['idle:zuno-platform']['pid'];new=self.control['processes']['recovery:zuno-platform']['pid'];self.replace(f'phase=recovery role=zuno-platform pid={new}',f'phase=recovery role=zuno-platform pid={old}')
    def test_app_restarted(self):
        old=self.control['processes']['recovery:zuno-settings']['pid'];self.replace(f'phase=recovery role=zuno-settings pid={old}',f'phase=recovery role=zuno-settings pid=9999')
    def test_epoch_reused(self):self.replace(str(self.control['restarted_epoch']),str(self.control['initial_epoch']))
    def test_gui_revision_diverged(self):self.replace('revision=3 reduced_motion=1 commits=1','revision=4 reduced_motion=1 commits=1')
    def test_unknown_ipc_error(self):self.replace('code=org.freedesktop.DBus.Error.Timeout','code=org.zunoos.Client.InvalidReply')
    def test_blocked_gui(self):
        a=self.text.index('M4_FAULT_PAUSED');b=self.text.index('M4_FAULT_RESUMED');s=self.text[:a]+self.text[a:b].replace('pending=1','pending=0')+self.text[b:];self.reject(s)
    def test_failed_unit(self):self.replace('M4_FAILED_UNITS_BEGIN\n','M4_FAILED_UNITS_BEGIN\nbad.service failed\n')
    def test_unclean_logout(self):self.replace('Result=success','Result=signal')
    def test_service_threads(self):self.replace('Threads:\t1','Threads:\t2')
    def test_buffer_growth(self):self.replace('buffers=2','buffers=5')
    def test_memory_budget(self):self.reject(re.sub(r'MemAvailable:\s+\d+ kB','MemAvailable: 100000 kB',self.text))
    def test_early_sample(self):self.reject(re.sub(r'M4_SAMPLE_BEGIN=1 uptime=[\d.]+','M4_SAMPLE_BEGIN=1 uptime=1.0',self.text))
    def test_idle_redraw(self):
        t=self.control['samples']['M4'][0]['uptime']+1
        self.replace('M4_INPUT_BEGIN',f'ZUNO_M4 DRAW mono={t} count=99 buffers=2 pending=0\nM4_INPUT_BEGIN')
    def test_independent_read_disagrees(self):self.replace('M4_STATE epoch=','MISSING_STATE epoch=')
    def test_missing_gui_commit(self):self.replace('commits=22','commits=23')

if __name__=='__main__':unittest.main()
