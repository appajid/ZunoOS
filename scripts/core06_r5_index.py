"""Validate the public R5 handoff and the previously reviewed index."""
from core06_r5 import *
handoff=home5
cid=cid5
old_index,old_cms,old_sig=ipin,cpin,sig
ipin='79693cce25674b52602d260b763a40e98bbcbc9a5c10d791d5be8c1c9bc82c0f'
kpin='3df392635909edb08ff047fa8136e46f96f6f8bedb58f34524e8c84ae2e6854f'
frozen,pins=frozen5()
packet=good('slotr5indexkit','both')
receipt=read(packet/'verified.json')
need(receipt['evidence']=='61cdbd4b7cdad5f6dec4fba26ae58a9f7b611e56258cea86ed5bf8a031cb2c04','kit evidence pin')
signkit=handoff/'Index-Offline-Signing'
sigpath=handoff/'release-index.cms'
index_path=r5/'release-index.json'
blob=verify['read_small'](index_path,verify['MAX_INDEX'])
need(signkit.resolve()==signkit and str(signkit)==receipt['path'] and
     sha(signkit/'SHA256SUMS')==receipt['kit_manifest']==kpin and
     digest(blob)==pins['index']==receipt['index']==ipin and
     blob==(signkit/index_path.name).read_bytes() and sha(signkit/verifier.name)==sha(verifier)
     and pins['checksums']==receipt['checksums'] and receipt['candidate']==cid,'R5 handoff')
for cpu in arches:
    folder=good('slotr5check',cpu)
    v=read(folder/'verified.json')
    need(v['index']==ipin and v['artifact_readback'] and v['source']==frozen.name and
         v['serial_sha256']==sha(folder/(cpu+'.serial.log')),'guest preflight')
def authenticate_r5():
    need(sigpath.resolve()==sigpath,'CMS path')
    sig=verify['read_small'](sigpath,65536)
    cpin=digest(sig)
    owner=os.environ.get('ZUNO_R5_CMS_SHA256')
    if owner:need(owner==cpin,'owner CMS digest')
    need(cpin not in [old_cms,cp,r1cms] and subprocess.check_output([openssl,'cms','-cmsout','-inform','DER','-outform','DER'],input=sig)==sig,'new DER CMS')
    verify['check_index_bytes'](openssl,blob,sig,trust,enrollment)
    return sig,cpin
