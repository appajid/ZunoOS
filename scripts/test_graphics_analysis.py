#!/usr/bin/env python3
"""Negative checks for false graphics acceptance, not UI implementation mocks."""
import unittest
from test_graphics import validate


def fixture():
    s='''zunoos-root: clean, 1/2 files
M3_GUEST arch=aarch64
ZUNO_M3 CONNECTED mono=19.0 uid=999
ZUNO_M3 DRAW mono=19.1 count=1 buffers=1
ZUNO_M3 FRAME mono=20.0 width=1024 height=768
M3_READY uptime=20.50
User=zuno
'''
    for i,t in enumerate([80.5,85.5,90.5],1):
        s+=f'M3_SAMPLE_BEGIN={i} uptime={t}\n'
        for k,v in dict(MemTotal=990000,MemAvailable=800000,MemFree=700000,Cached=80000,SReclaimable=20000,Shmem=3000,Slab=30000,KernelStack=1000,PageTables=500).items():
            s+=f'{k}: {v} kB\n'
        s+=f'cpu  {100*i} 0 {50*i} {10000*i} 0 0 0 0 0 0\nM3_SAMPLE_END={i}\n'
    warm=s[s.index('M3_SAMPLE_BEGIN=1'):].replace('M3_SAMPLE','M3_WARM_SAMPLE')
    for a,b in [('80.5','120.5'),('85.5','125.5'),('90.5','130.5')]: warm=warm.replace('uptime='+a,'uptime='+b)
    action_lines=''.join(f'ZUNO_M3 ACTION mono={100+i/10} source={"pointer" if i==2 else "keyboard"} selected={i%2} actions={i}\n' for i in range(1,22))
    return s+'''M3_PSS_KIB=40000
M3_FAILED_UNITS_BEGIN
M3_FAILED_UNITS_END
M3_IDLE_END
'''+action_lines+'''ZUNO_M3 DRAW mono=102 count=22 buffers=2
'''+ 'M3_WARM_READY uptime=110.5\n'+warm+'''M3_POST_INPUT_END
ZUNO_M3 LOGOUT mono=133 source=pointer
ZUNO_M3 EXIT mono=104 clean=1
M3_LOGOUT_CHECK_BEGIN
ActiveState=inactive
Result=success
ExecMainStatus=0
M3_LOGOUT_CHECK_END
'''


class AcceptanceChecks(unittest.TestCase):
    def test_valid_control(self):
        self.assertGreater(validate(fixture(),'arm64')['idle_memory_mib'],0)

    def test_journal_console_prefixes(self):
        text='\n'.join('[   99.1] boot-evidence[123]: '+line for line in fixture().splitlines())
        self.assertEqual(validate(text,'arm64'),validate(fixture(),'arm64'))

    def reject(self, old, new):
        self.assertIn(old,fixture())
        with self.assertRaises(ValueError): validate(fixture().replace(old,new),'arm64')

    def test_wrong_architecture(self): self.reject('arch=aarch64','arch=x86_64')
    def test_root_client(self): self.reject('uid=999','uid=0')
    def test_root_compositor(self): self.reject('User=zuno','User=root')
    def test_missing_fsck(self): self.reject('zunoos-root: clean','Warning: fsck not present')
    def test_missing_frame(self): self.reject('ZUNO_M3 FRAME','ZUNO_M3 NOT_FRAME')
    def test_missing_pointer_delivery(self): self.reject('source=pointer selected=0','source=other selected=0')
    def test_bad_teardown(self): self.reject('ActiveState=inactive','ActiveState=active')
    def test_missing_teardown(self): self.reject('M3_LOGOUT_CHECK_END','MISSING')
    def test_failed_units(self): self.reject('M3_FAILED_UNITS_BEGIN\n','M3_FAILED_UNITS_BEGIN\nbad.service failed\n')
    def test_early_sample(self): self.reject('uptime=80.5','uptime=60.5')
    def test_ram_drift(self): self.reject('M3_SAMPLE_END=3','MemAvailable: 700000 kB\nM3_SAMPLE_END=3')
    def test_idle_redraw(self): self.reject('M3_IDLE_END','ZUNO_M3 DRAW mono=95 count=2 buffers=2\nM3_IDLE_END')
    def test_buffer_growth(self): self.reject('count=22 buffers=2','count=22 buffers=5')
    def test_idle_cpu_load(self): self.reject('cpu  300 0 150','cpu  300000 0 150')
    def test_missing_input_actions(self): self.reject('actions=21','actions=20')
    def test_font_cache_error(self): self.reject('M3_READY uptime=20.50','Fontconfig error: No writable cache directories\nM3_READY uptime=20.50')
    def test_duplicate_memory_field(self): self.reject('M3_SAMPLE_END=3','MemTotal: 990000 kB\nM3_SAMPLE_END=3')
    def test_pss_budget(self): self.reject('M3_PSS_KIB=40000','M3_PSS_KIB=400000')
    def test_memory_budget(self): self.reject('MemAvailable: 800000','MemAvailable: 200000')
    def test_warm_memory_growth(self):
        text=fixture(); pos=text.index('M3_WARM_READY')
        text=text[:pos]+text[pos:].replace('800000','780000')
        with self.assertRaises(ValueError): validate(text,'arm64')

    def fault_fixture(self, error='Wayland disconnected'):
        return fixture().split('M3_IDLE_END')[0]+'''M3_IDLE_END
M3_FAULT_INJECT compositor-sigkill
ZUNO_M3 ERROR mono=100 '''+error+'''
M3_LOGOUT_CHECK_BEGIN
ActiveState=failed
Result=signal
ExecMainStatus=9
M3_LOGOUT_CHECK_END
'''

    def test_injected_disconnect_is_expected(self):
        self.assertIsNone(validate(self.fault_fixture(),'arm64',True)['warm_samples'])

    def test_fault_does_not_hide_other_errors(self):
        with self.assertRaises(ValueError): validate(self.fault_fixture('missing globals'),'arm64',True)


if __name__=='__main__': unittest.main()
