from pathlib import Path
import json,hashlib,difflib,tarfile
E=Path('evidence/m15.1-r4');pub=json.loads(Path('evidence/m14.10-r2/publication-verification.json').read_text());folder=Path(pub['path']);sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();p=folder/'SOURCE_MANIFEST.json';assert sha(p)==pub['files'][p.name];manifest=json.loads(p.read_text());archive=folder/'ZunoOS_M14_10_Source_and_Verified_Evidence.tar.gz';assert sha(archive)==pub['files'][archive.name]
changed={'hardware-native/desktop.hpp','hardware-native/build.sh','hardware-native/desktop.cpp','hardware-native/session.cpp','hardware-native/notifications.cpp','hardware-native/notifications.hpp'};new={'hardware-native/skin.hpp','config/appearance/bus.conf','config/appearance/session.conf','config/appearance/dark','assets/wallpapers/ZunoOS_Wallpaper_1_4K.png','assets/wallpapers/zuno-waves-1280.png','tools/prepare-wallpaper.cpp'};new.update(str(p) for p in Path('assets/wallpapers/library-v1').iterdir() if p.is_file());new.update({'hardware-native/wallpapers.hpp','assets/wallpapers/library-sources.json','scripts/prepare-wallpaper-library.py'});unchanged={};changes={}
with tarfile.open(archive) as tf:
 for n,r in manifest.items():
  if not n.startswith(('hardware-native/','controls/','app-runtime/','updates-m142-r4/','compositor/','config/')):continue
  h=sha(n)
  if n in changed:
   b=tf.extractfile(n).read();assert hashlib.sha256(b).hexdigest()==r['sha256'];baseline=E/'baseline-sources'/n;baseline.parent.mkdir(parents=True,exist_ok=True);baseline.write_bytes(b);assert h!=r['sha256'];changes[n]=h
   (E/'baseline-sources'/(n.replace('/','_')+'.diff')).write_text(''.join(difflib.unified_diff(b.decode().splitlines(True),Path(n).read_text().splitlines(True),fromfile='M14.10/'+n,tofile='M15.1/'+n)))
  else:assert h==r['sha256'],n;unchanged[n]=h
assert set(changes)==changed
for n in new:assert n not in manifest;changes[n]=sha(n)
(E/'production-source-provenance.json').write_text(json.dumps({'result':'verified','baseline':'verified M14.10 local source publication','baseline_manifest_sha256':sha(p),'unchanged':unchanged,'intentional_changes':changes,'new_sources':sorted(new)},indent=2)+'\n')
print('M151_SOURCE_PROVENANCE_VERIFIED',len(unchanged),len(changes))
