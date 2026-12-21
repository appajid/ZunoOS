#!/usr/bin/env python3
from pathlib import Path
import subprocess,tempfile,json,hashlib
E=Path('evidence/m13-r7');sdk=Path('/var/tmp/zuno-compiler.m4-arm64');rows={}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
for a in ['arm64','amd64']:
 d=Path(f'build/m13-gpu-r2-{a}');src=sdk/f'src-m13-virtgpu-r2-{a}';original=sdk/'zuno-kernel734/drivers/gpu/drm/virtio';changed=[]
 for p in sorted(original.iterdir()):
  if p.is_file() and p.suffix in ['.c','.h'] or p.is_file() and p.name in ['Makefile','Kconfig']:
   if p.read_bytes()!=(src/p.name).read_bytes():changed.append(p.name)
 assert changed==['virtgpu_kms.c'],changed
 assert sha(d/'virtgpu-s3.patch')==sha(Path('tests/m13/virtgpu-s3.patch'))
 assert sha(d/'virtio-gpu.ko')==sha(Path(f'build/m13-r7-{a}/tools/virtio-gpu.ko'))
 assert sha(d/'virtgpu-build-id')==sha(Path(f'build/m13-r7-{a}/tools/virtgpu-build-id'))
 b=(d/'virtio-gpu.ko').read_bytes();magic=b'~Module signature appended~\n';assert b.endswith(magic);header=b[-len(magic)-12:-len(magic)];assert header[2]==2 and header[3:8]==bytes(5);n=int.from_bytes(header[8:12],'big');end=len(b)-len(magic)-12;start=end-n;assert 0<start<end
 with tempfile.TemporaryDirectory() as td:
  t=Path(td);(t/'unsigned.ko').write_bytes(b[:start]);(t/'signature.der').write_bytes(b[start:end]);cert=d/'signer-certificate.pem'
  subprocess.run(['openssl','x509','-inform','DER','-in',str(sdk/f'kernel734-out-{a}/certs/signing_key.x509'),'-out',str(cert)],check=True)
  r=subprocess.run(['openssl','cms','-verify','-binary','-inform','DER','-in',str(t/'signature.der'),'-content',str(t/'unsigned.ko'),'-certfile',str(cert),'-noverify','-out','/dev/null'],capture_output=True,text=True);assert r.returncode==0,r.stderr
 rows[a]={'signed_module_bytes':len(b),'signed_module_sha256':sha(d/'virtio-gpu.ko'),'runtime_build_id_note_sha256':sha(d/'virtgpu-build-id'),'public_certificate_sha256':sha(cert),'CMS_cryptographic_signature_verified':True,'only_changed_kernel_source':changed,'scope':'external native-2D QA initrd override; production integration pending'}
(E/'driver-qualification.json').write_text(json.dumps({'result':'verified','architectures':rows},indent=2)+'\n');print('M13_DRIVER_SIGNATURE_AND_SOURCE_VERIFIED')
