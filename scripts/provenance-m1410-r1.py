from pathlib import Path
import json,hashlib,difflib
E=Path('evidence/m14.10-r1');pub=json.loads(Path('evidence/m14.8-r1/publication-verification.json').read_text());p=Path(pub['path'])/'SOURCE_MANIFEST.json';sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();assert sha(p)==pub['files']['SOURCE_MANIFEST.json'];manifest=json.loads(p.read_text());changed={'hardware-native/desktop.cpp','hardware-native/desktop.hpp','hardware-native/system-info.hpp','controls/src/system_info.rs'};new={'hardware-native/system-report.hpp'};unchanged={};changes={}
for n,r in manifest.items():
 if not n.startswith(('hardware-native/','controls/','app-runtime/','updates-m142-r4/','compositor/','config/')):continue
 h=sha(n)
 if n in changed:
  baseline=E/'baseline-sources'/n;assert sha(baseline)==r['sha256'];assert h!=r['sha256'];changes[n]=h
  (E/'baseline-sources'/(n.replace('/','_')+'.diff')).write_text(''.join(difflib.unified_diff(baseline.read_text().splitlines(True),Path(n).read_text().splitlines(True),fromfile='M14.8/'+n,tofile='M14.10/'+n)))
 else:assert h==r['sha256'],n;unchanged[n]=h
assert set(changes)==changed
for n in new:changes[n]=sha(n)
(E/'production-source-provenance.json').write_text(json.dumps({'result':'verified','baseline':'verified M14.8 local publication','baseline_manifest_sha256':sha(p),'unchanged':unchanged,'intentional_changes':changes,'new_sources':sorted(new)},indent=2)+'\n');print('M1410_SOURCE_PROVENANCE_VERIFIED',len(unchanged),len(changes))
