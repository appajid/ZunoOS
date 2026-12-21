from pathlib import Path
import subprocess,tempfile,hashlib,json
sdk=Path('/var/tmp/zuno-compiler.m4-arm64');d=Path('build/m13-lpc-r3-amd64');ko=d/'lpc_ich.ko';b=ko.read_bytes();magic=b'~Module signature appended~\n';assert b.endswith(magic);h=b[-len(magic)-12:-len(magic)];assert h[2]==2 and h[3:8]==bytes(5);end=len(b)-len(magic)-12;start=end-int.from_bytes(h[8:12],'big');assert 0<start<end
source=(d/'lpc_ich.c').read_text();assert 'dmi_match(DMI_SYS_VENDOR, \"QEMU\")' in source and 'dev->device != 0x2918' in source;assert '.suspend_noirq' in source and '.resume_noirq' in source and 'qemu_sci_enable' in source and '~(1 | 0x2000)' in source
assert (d/'lpc-qemu-s3.patch').read_bytes()==Path('tests/m13/lpc-qemu-s3.patch').read_bytes()
assert 'CONFIG_MFD_CORE=y\n' in (sdk/'kernel734-out-amd64/.config').read_text()
cert=d/'signer-certificate.pem';subprocess.run(['openssl','x509','-inform','DER','-in',str(sdk/'kernel734-out-amd64/certs/signing_key.x509'),'-out',str(cert)],check=True)
with tempfile.TemporaryDirectory() as td:
 p=Path(td);(p/'content').write_bytes(b[:start]);(p/'signature').write_bytes(b[start:end]);r=subprocess.run(['openssl','cms','-verify','-binary','-inform','DER','-in',str(p/'signature'),'-content',str(p/'content'),'-certfile',str(cert),'-noverify','-out','/dev/null'],capture_output=True,text=True);assert r.returncode==0,r.stderr
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
r={'result':'verified','bytes':len(b),'module_sha256':sha(ko),'project_QEMU_only_PM_patch':True,'built_in_MFD_core_available':True,'CMS_cryptographic_signature_verified':True,'public_certificate_sha256':sha(cert),'build_id_note_sha256':sha(d/'lpc-build-id'),'scope':'x86 Q35 bridge driver closure; real hardware unqualified'}
Path('evidence/m13-final/lpc-r3-driver-qualification.json').write_text(json.dumps(r,indent=2)+'\n');print('M13_LPC_DRIVER_QUALIFIED',len(b))
