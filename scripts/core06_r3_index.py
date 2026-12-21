"""Validate the public R3 handoff and the previously reviewed index."""
from core06_r3_package import *
ipin='f937a6ddadfaa2c6030870fb86c1e68a2597f2ab5ebfa7b84de8c17c7ac70c1e'
kpin='d8941bed4ec4c498dad80874c0cf74d03b629b21a7f2456363299dbd8ad6541f'
frozen,pins=frozen_r3()
packet=good('slotr3indexkit','both')
receipt=read(packet/'verified.json')
signkit=handoff/'Index-Offline-Signing'
sigpath=handoff/'release-index.cms'
index_path=r3/'release-index.json'
blob=verify['read_small'](index_path,verify['MAX_INDEX'])
need(signkit.resolve()==signkit and str(signkit)==receipt['path'] and
     sha(signkit/'SHA256SUMS')==receipt['kit_manifest']==kpin and
     digest(blob)==pins['index']==receipt['index']==ipin and
     blob==(signkit/index_path.name).read_bytes() and sha(signkit/verifier.name)==sha(verifier)
     and pins['checksums']==receipt['checksums'] and receipt['candidate']==cid,'R3 handoff')
for cpu in arches:
    folder=good('slotr3check',cpu)
    v=read(folder/'verified.json')
    need(v['index']==ipin and v['artifact_readback'] and v['source']==frozen.name and
         v['serial_sha256']==sha(folder/(cpu+'.serial.log')),'guest preflight')
def authenticate_r3():
    need(sigpath.resolve()==sigpath,'CMS path')
    sig=verify['read_small'](sigpath,65536)
    cpin=digest(sig)
    need(cpin not in [cp,r1cms] and subprocess.check_output([openssl,'cms','-cmsout','-inform','DER','-outform','DER'],input=sig)==sig,'new DER CMS')
    verify['check_index_bytes'](openssl,blob,sig,trust,enrollment)
    return sig,cpin
