from f18_common import *
runpy.run_path(str(scripts/'f18_receipt.py'))
for name in ['verification.json','host-verification.json']:
    need(read(out/name)==read(evidence/'signed'/name),'signed receipt changed')
groups={}
for group in ['Evidence-SHA256SUMS','signed/Evidence-SHA256SUMS','clean-install/SHA256SUMS','automatic-rollback-retry/SHA256SUMS']:
    manifest=evidence/group
    seen=set()
    for line in manifest.read_text().splitlines():
        digest0,rel=line.split('  ',1)
        p=(manifest.parent/rel).resolve()
        need(p.is_relative_to(evidence) and p not in seen and p.is_file(),rel)
        need(sha(p)==digest0,'evidence mismatch '+rel)
        seen.add(p)
    groups[group]=dict(entries=len(seen),sha256=sha(manifest))
    print('Rechecked',group,len(seen))
write(out/'evidence.json',groups)
