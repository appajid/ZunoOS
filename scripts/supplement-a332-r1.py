from pathlib import Path
import json,subprocess,tempfile,hashlib
private=Path(json.loads(Path('config/storage.local.json').read_text())['private_root'])/'a332-qualification-r1';beta=private/'beta'
def run(args):subprocess.run([str(x) for x in args],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
for a in ['arm64','amd64']:
 d=Path('build/a332-r1-'+a)/'bundles';m=json.loads((d/'cases.json').read_text())
 with tempfile.TemporaryDirectory() as td:
  t=Path(td);good=(d/'bundles/good.raucb').read_bytes();n=int.from_bytes(good[-8:],'big');(t/'cms.der').write_bytes(good[-8-n:-8]);run(['openssl','cms','-verify','-binary','-inform','DER','-in',t/'cms.der','-CAfile',beta/'ca.pem','-purpose','any','-out',t/'manifest.raucm'])
  run(['openssl','cms','-sign','-binary','-nodetach','-md','sha1','-in',t/'manifest.raucm','-signer',beta/'good.pem','-inkey',beta/'good.key.pem','-certfile',beta/'ca.pem','-outform','DER','-out',t/'sha1.der']);sig=(t/'sha1.der').read_bytes();(d/'bundles/sha1.raucb').write_bytes(good[:-8-n]+sig+len(sig).to_bytes(8,'big'));m['cases'].append({'kind':'bundle','name':'sha1','expected':2})
  content=t/'content';content.mkdir();run(['openssl','cms','-verify','-binary','-inform','DER','-in',t/'cms.der','-CAfile',beta/'ca.pem','-purpose','any','-out',content/'manifest.raucm'])
  # Original public fixture root bytes are reused, not rebuilt under old names.
  # Extract through RAUC with explicit trusted public keyring on the compiler.
  extract=t/'extract';run(['rauc','--keyring='+str(Path('build/a332-public-r2/fresh-keyring.pem')),'extract',d/'bundles/good.raucb',extract]);(extract/'manifest.raucm').write_bytes((content/'manifest.raucm').read_bytes())
  run(['rauc','bundle','--cert='+str(beta/'weak.pem'),'--key='+str(beta/'weak.key.pem'),'--intermediate='+str(beta/'ca.pem'),extract,d/'bundles/weak.raucb']);m['cases'].append({'kind':'bundle','name':'weak','expected':2})
 (d/'cases.json').write_text(json.dumps(m,indent=2)+'\n')
print('A332_SUPPLEMENT_READY',flush=True)
