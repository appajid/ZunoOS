"""Rehearse the rescue-only offline kit with disposable encrypted keys."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

signer = runpy.run_path(str(Path(__file__).with_name('sign-managed-alpha-offline.py')))
ssl = '/opt/homebrew/opt/openssl@3/bin/openssl'


class RescueOnly(unittest.TestCase):
    def test_two_detached_signatures_match_reviewed_pins(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            custody = root/'disposable'
            role = custody/'private/rescue'
            role.mkdir(parents=True)
            phrase = 'isolated-fixture-only'
            subprocess.run([ssl, 'req','-new','-x509','-newkey','rsa:2048','-days','1','-subj','/CN=disposable',
                            '-keyout',role/'leaf.key.pem','-out',role/'leaf.pem','-passout','stdin'],
                           input=(phrase+'\n').encode(),check=True,capture_output=True)
            fingerprint = hashlib.sha256(subprocess.check_output([ssl,'x509','-in',role/'leaf.pem','-outform','DER'])).hexdigest()
            enrollment = root/'enrollment.txt'
            enrollment.write_text('isolated test enrollment\n')
            inputs = {}
            for arch in signer['ARCHES']:
                pin = root/f'{arch}-rescue-template-pin.txt'
                pin.write_text(f'ZUNO_RESCUE_PIN_V1\n{arch} '+hashlib.sha256(arch.encode()).hexdigest()+'\n')
                inputs[pin.name] = signer['sha'](pin.read_bytes())
            request = root/'signing-request.json'
            request.write_text(json.dumps(dict(channel='managed-alpha',purpose='managed-alpha-qemu-1.3.10-rescue',
                enrollment_manifest_sha256=signer['sha'](enrollment.read_bytes()),leaf_der_sha256={'rescue':fingerprint},inputs=inputs)))
            argv=['signer','--packet',str(root),'--custody',str(custody),'--output',str(root/'export'),
                  '--enrollment',str(enrollment),'--expected-request-sha256',signer['sha'](request.read_bytes()),'--openssl',ssl]
            with patch.object(sys,'argv',argv), patch('builtins.open',return_value=io.StringIO()), \
                 patch('builtins.input',return_value='SIGN-ALPHA'), patch.dict(signer['main'].__globals__,getpass=lambda _:phrase), \
                 contextlib.redirect_stdout(io.StringIO()):
                signer['main']()
            self.assertEqual(sorted(p.name for p in (root/'export').iterdir()),['amd64-rescue.cms','arm64-rescue.cms'])
            for arch in signer['ARCHES']:
                verify=[ssl,'cms','-verify','-inform','DER','-binary','-nointern','-certfile',role/'leaf.pem',
                        '-CAfile',role/'leaf.pem','-in',root/'export'/f'{arch}-rescue.cms','-content']
                pin=root/f'{arch}-rescue-template-pin.txt'
                self.assertEqual(subprocess.check_output(verify+[pin],stderr=subprocess.DEVNULL),pin.read_bytes())
                other='amd64' if arch=='arm64' else 'arm64'
                self.assertNotEqual(subprocess.run(verify+[root/f'{other}-rescue-template-pin.txt'],capture_output=True).returncode,0)


if __name__=='__main__':
    unittest.main()
