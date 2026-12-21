"""Read back only the public kit, parent and existing logs before signing."""
from core06_r5_index import *
need(arch=='both','shared control')
subprocess.run(['/usr/bin/shasum','-a','256','-c','SHA256SUMS'],cwd=signkit,check=True)
need(sha(packet/'evidence.sha256')==receipt['evidence'],'evidence manifest')
for line in (packet/'evidence.sha256').read_text().splitlines():
    h,n=line.split('  ',1)
    path=Path(n)
    if path.name in ('roadmap_progress.py','f18_queue.py'):
        path=handoff/'pre-signing-scripts'/path.name
    need(path.stat().st_size<2000000 and sha(path)==h,'kit evidence '+n)

need(sha(trust/'enrollment.txt')==enrollment and sha(packet/'Verified-results.md')==receipt['report'],'identity and report')
need(not os.path.lexists(sigpath),'handoff already signed')
write(out/'verified.json',dict(index=ipin,kit=kpin,enrollment=enrollment,evidence=receipt['evidence'],
      public_only=True,cms='pending',physical_arm64='pending',release=False))
print('Public R5 handoff verified. Awaiting CMS.',ipin)
