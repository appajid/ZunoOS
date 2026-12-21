from pathlib import Path
import json,hashlib,subprocess,re,tempfile
E=Path('evidence/m15.1-r5');rows={}
for a in ['arm64','amd64']:
 rev='r8'
 native_sizes={}
 for n,limit in [('zuno-settings',None),('zuno-controls',None),('controls-probe',32768)]:
  path=Path(f'build/m151-r5-{a}')/n;data=path.read_bytes();assert data[:4]==b'\x7fELF'
  sdk=Path('/var/tmp/zuno-compiler.m4-'+a)
  elfpath=f'/out-m151-preflight-{rev}/zuno-settings' if n=='zuno-settings' else f'/src-m151-preflight-{rev}/controls/target/release/zuno-controls' if n=='zuno-controls' else f'/out-m151-preflight-{rev}/controls-probe'
  assert data==(sdk/elfpath.lstrip('/')).read_bytes()
  assert data[4:6]==bytes([2,1]) and int.from_bytes(data[18:20],'little')==(183 if a=='arm64' else 62)
  out=subprocess.check_output(['chroot',str(sdk),'/usr/bin/readelf','-lW',elfpath],text=True)
  assert 'GNU_RELRO' in out
  loads=[line for line in out.splitlines() if line.lstrip().startswith('LOAD ')]
  assert loads and all(not ('W' in ''.join(line.split()[6:-1]) and 'E' in ''.join(line.split()[6:-1])) for line in loads)
  assert all(int(line.split()[-1],16)==4096 for line in loads)
  stack=next(line for line in out.splitlines() if 'GNU_STACK' in line);assert 'E' not in ''.join(stack.split()[6:-1])
  if limit:assert len(data)<=limit
  else:
   baseline=subprocess.check_output(['unsquashfs','-cat',f'build/m1410-r2-{a}/root-v1.squashfs','usr/lib/zunoos/'+('zuno-shell' if n=='zuno-settings' else n)])
   assert len(data)-len(baseline)<=65536
  native_sizes[n]={'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
 # Unchanged private input module: check actual ABI/LOAD alignment and protections.
 module=Path('/var/tmp/zuno-compiler.m4-'+a)/'out-m151-input-v4/keyboard.so';b=module.read_bytes()
 assert int.from_bytes(b[18:20],'little')==(183 if a=='arm64' else 62)
 out=subprocess.check_output(['chroot',str(sdk),'/usr/bin/readelf','-lW','/out-m151-input-v4/keyboard.so'],text=True)
 loads=[x for x in out.splitlines() if x.lstrip().startswith('LOAD ')]
 assert loads and all(int(x.split()[-1],16)==4096 and not ('W' in ''.join(x.split()[6:-1]) and 'E' in ''.join(x.split()[6:-1])) for x in loads)
 assert 'GNU_RELRO' in out and 'E' not in ''.join(next(x for x in out.splitlines() if 'GNU_STACK' in x).split()[6:-1])
 (E/f'{a}-changed-native.json').write_text(json.dumps({'result':'verified','artifacts':native_sizes},indent=2)+'\n')
 for v in ['v1','v2','badboot']:
  r=json.loads((E/f'{a}-{v}-root-separation.json').read_text());assert r['result']=='verified'
  if v=='v1':rows[a]=r['retained_project_elf']
 for n in ['agent.sh','bus-policy.sh','lifecycle.sh','isolation.sh','runtime-probe','notify-owner','controls-probe','SHA256SUMS']:
  p=Path(f'build/m151-r5-{a}/tools')/n;assert p.exists()
 side=json.loads((E/f'{a}-sidecar.json').read_text());old=Path(f'build/m1410-r2-{a}/initrd.img').read_bytes();new=Path(f'build/m151-r5-{a}/observer-initrd.img').read_bytes()
 assert side['original_prefix_identical'] and new[:len(old)]==old and hashlib.sha256(new).hexdigest()==side['observer_sha256']
 offset=(len(old)+3)//4*4;entries={}
 while True:
  assert new[offset:offset+6]==b'070701';h=new[offset+6:offset+110];values=[int(h[i:i+8],16) for i in range(0,104,8)];size=values[6];namesize=values[11]
  name=new[offset+110:offset+110+namesize-1].decode();offset=(offset+110+namesize+3)//4*4;data=new[offset:offset+size];offset=(offset+size+3)//4*4
  if name=='TRAILER!!!':break
  assert name not in entries;entries[name]=data
 assert offset==len(new) and set(entries)==set(side['entries'])
 for name,data in entries.items():assert hashlib.sha256(data).hexdigest()==side['entries'][name]
 assert entries['scripts/init-bottom/01-zuno-m147']==Path('tests/m1410/initramfs-bottom').read_bytes()
 expected=side['original_order'].replace('/scripts/init-bottom/udev "$@"','/scripts/init-bottom/01-zuno-m147 "$@"\n\n/scripts/init-bottom/udev "$@"')
 assert entries['scripts/init-bottom/ORDER']==expected.encode()
 assert sum(p.stat().st_size for p in Path(f'build/m151-r5-{a}/tools').iterdir())<=2*1024**2
(E/'native-elf-audit.json').write_text(json.dumps({'result':'verified','scope':'twelve project ELF paths: nine unchanged from verified input feature (eight M14.10 plus input module), three C++ roles explicitly rebuilt; automated QA absent','architectures':rows},indent=2)+'\n')
(E/'root-separation-audit.json').write_text(json.dumps({'result':'verified','root_absence_and_policies':'v1/v2/badboot per ABI verified','normal_initrd':'unchanged original; separate diagnostic prefix verified','external_tools_max_bytes':2*1024**2,'diagnostic_not_production':True},indent=2)+'\n')
