"""Check that faults never count as Android timeouts or successful launches."""
import runpy
from pathlib import Path
from tempfile import TemporaryDirectory

scripts=Path(__file__).resolve().parent
guest=runpy.run_path(str(scripts/'run-managed-alpha-qemu.py'))['Guest']
gate=runpy.run_path(str(scripts/'check-1315-android.py'))
old=gate['reports']/'amd64/fresh-1/boot.log'
traces = [old.read_bytes(),b'[  118.0] Oops: int3: 0000', b'[  118] Internal error: Oops',
          b'[   80] Kernel panic - not syncing: Fatal exception in interrupt']
with TemporaryDirectory() as td:
    log=Path(td)/'boot.log'
    g=guest.__new__(guest)
    g.log=log
    g.unlock_count=0
    def unexpected(*args):
        raise AssertionError('Unexpected repeated unlock')
    g.send=unexpected
    for data in traces:
        log.write_bytes(data+b'\nEnter passphrase for test\nZUNO_APK_LAUNCHED\n')
        g.offset=len(data)
        try:
            g.wait('ZUNO_APK_LAUNCHED',key='unused')
        except RuntimeError as err:
            assert 'guest kernel' in str(err)
        else:
            raise AssertionError('Accepted faulty boot')
    log.write_bytes(b'[1.0] ZUNO_APK_LAUNCHED\n')
    g.offset=0
    assert g.wait('ZUNO_APK_LAUNCHED').endswith(b'ZUNO_APK_LAUNCHED')
    valid=(gate['reports']/'amd64/fresh-2-cold/boot.log').read_bytes()
    for bad in (traces[1],b'Android startup deadline reached',b'reboot: Restarting system',
                b'ZUNO_APK_START task=install',b'HEALTH_FAILED slot=B'):
        log.write_bytes(valid+b'\n'+bad+b'\n')
        try:
            gate['check_boot'](log,'amd64',False)
        except ValueError:
            continue
        raise AssertionError('Accepted invalid log')
    log.write_bytes(valid)
    assert gate['check_boot'](log,'amd64',False)['open_s']>0
print('PASS   Four prior-fault checks, five invalid Android traces and two positive controls')
