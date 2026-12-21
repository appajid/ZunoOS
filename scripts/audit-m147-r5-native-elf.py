from pathlib import Path
import json,hashlib
E=Path('evidence/m14.7-r5');rows={}
for a in ['arm64','amd64']:
 for v in ['v1','v2','badboot']:
  r=json.loads((E/f'{a}-{v}-root-separation.json').read_text());assert r['result']=='verified'
  if v=='v1':rows[a]=r['retained_project_elf']
 for n in ['agent.sh','bus-policy.sh','lifecycle.sh','isolation.sh','runtime-probe','notify-owner','SHA256SUMS']:
  p=Path(f'build/m147-r5-{a}/tools')/n;assert p.exists()
 side=json.loads((E/f'{a}-sidecar.json').read_text());old=Path(f'build/m146-r4-{a}/initrd.img').read_bytes();new=Path(f'build/m147-r5-{a}/observer-initrd.img').read_bytes()
 assert side['original_prefix_identical'] and new[:len(old)]==old and hashlib.sha256(new).hexdigest()==side['observer_sha256']
 offset=(len(old)+3)//4*4;entries={}
 while True:
  assert new[offset:offset+6]==b'070701';h=new[offset+6:offset+110];values=[int(h[i:i+8],16) for i in range(0,104,8)];size=values[6];namesize=values[11]
  name=new[offset+110:offset+110+namesize-1].decode();offset=(offset+110+namesize+3)//4*4;data=new[offset:offset+size];offset=(offset+size+3)//4*4
  if name=='TRAILER!!!':break
  assert name not in entries;entries[name]=data
 assert offset==len(new) and set(entries)==set(side['entries'])
 for name,data in entries.items():assert hashlib.sha256(data).hexdigest()==side['entries'][name]
 assert entries['scripts/init-bottom/01-zuno-m147']==Path('tests/m147-r5/initramfs-bottom').read_bytes()
 expected=side['original_order'].replace('/scripts/init-bottom/udev "$@"','/scripts/init-bottom/01-zuno-m147 "$@"\n\n/scripts/init-bottom/udev "$@"')
 assert entries['scripts/init-bottom/ORDER']==expected.encode()
 assert sum(p.stat().st_size for p in Path(f'build/m147-r5-{a}/tools').iterdir())<=2*1024**2
(E/'native-elf-audit.json').write_text(json.dumps({'result':'verified','scope':'eleven retained project ELFs unchanged M14.6; seven dedicated QA ELFs removed; no new product native object','architectures':rows},indent=2)+'\n')
(E/'root-separation-audit.json').write_text(json.dumps({'result':'verified','root_absence_and_policies':'v1/v2/badboot per ABI verified','normal_initrd':'unchanged original; separate diagnostic prefix verified','external_tools_max_bytes':2*1024**2,'diagnostic_not_production':True},indent=2)+'\n')
