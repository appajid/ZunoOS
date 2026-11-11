import unittest
from measure import parse_log

class MeasurementTests(unittest.TestCase):
    def fixture(self):
        body='ZUNOOS_BOOT_OK arch=aarch64\nNAME=ZunoOS\nID=zunoos\nREADY_UPTIME_SECONDS=12\nActiveEnterTimestampMonotonic=11000000\nFinishTimestampMonotonic=11500000\nUserspaceTimestampMonotonic=5000000\n'
        for i in range(1,4):
            body+=f'SAMPLE_BEGIN={i}\nSAMPLE_UPTIME_SECONDS={67+i*5}\n'
            for key,value in dict(MemTotal=1000000,MemAvailable=900000,Cached=20000,SReclaimable=1000,Shmem=500,SUnreclaim=4000,KernelStack=100,PageTables=200,Slab=5000).items(): body+=f'{key}: {value} kB\n'
            body+=f'cpu  1 0 1 {i*100} 0 0 0 0 0 0\nSAMPLE_END={i}\n'
        body+='PSS_KIB=10000\nPSS_MAPPED_PROCESSES=15\nPSS_SKIPPED_PROCESSES=100\nZUNOOS_SERVICES\nZUNOOS_BOOT_EVIDENCE_END\n'
        return '\n'.join('[ 12.0] boot-evidence[123]: '+line for line in body.splitlines())
    def test_valid_units_and_conversion(self):
        result=parse_log(self.fixture(),'arm64')
        self.assertEqual(result['console_target_seconds'],11)
        self.assertEqual(result['idle_memory_mib'],100000/1024)
        self.assertEqual(result['guest_idle_percent'],100)
    def test_reject_identity(self):
        with self.assertRaises(ValueError): parse_log(self.fixture(),'amd64')
    def test_reject_split_key_value(self):
        with self.assertRaises(ValueError): parse_log(self.fixture().replace('READY_UPTIME_SECONDS=12','READY_UPTIME_SECONDS=\n[ 12.0] boot-evidence[124]: 12'),'arm64')
    def test_reject_pss_inside_ram_window(self):
        with self.assertRaises(ValueError): parse_log(self.fixture().replace('SAMPLE_END=1','PSS_KIB=10000\n[ 12.0] boot-evidence[124]: SAMPLE_END=1'),'arm64')
    def test_reject_missing_fsck(self):
        with self.assertRaises(ValueError): parse_log(self.fixture()+'\nWarning: fsck not present, so skipping root file system','arm64')
    def test_reject_early_sample(self):
        with self.assertRaises(ValueError): parse_log(self.fixture().replace('SAMPLE_UPTIME_SECONDS=72','SAMPLE_UPTIME_SECONDS=20'),'arm64')
    def test_reject_failed_unit(self):
        with self.assertRaises(ValueError): parse_log(self.fixture().replace('ZUNOOS_BOOT_EVIDENCE_END','broken.service loaded failed failed\n[ 12.0] boot-evidence[123]: ZUNOOS_BOOT_EVIDENCE_END'),'arm64')
    def test_reject_incomplete(self):
        with self.assertRaises(ValueError): parse_log(self.fixture().replace('SAMPLE_END=3','SAMPLE_END=4'),'arm64')
    def test_reject_memory_drift(self):
        with self.assertRaises(ValueError): parse_log(self.fixture().replace('MemAvailable: 900000','MemAvailable: 800000',1),'arm64')

if __name__=='__main__': unittest.main()
