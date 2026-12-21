from pathlib import Path
import subprocess,json,hashlib,sys,tempfile,re
arch=sys.argv[1];E=Path('evidence/m15.2-r1');d=Path(f'build/m152-r1-{arch}');old=Path(f'build/m151-r6-{arch}/root-v1.squashfs');new=d/'root-v1.squashfs'
roles={'usr/lib/zunoos/zuno-shell','usr/lib/zunoos/zuno-picker','usr/lib/zunoos/settings/zuno-settings','usr/share/zuno/sample-bundle/zuno-settings'}
manifests={'usr/lib/zunoos/settings/manifest','usr/share/zuno/sample-bundle/manifest'}
def listing(p):
 out=subprocess.check_output(['unsquashfs','-lln',str(p)],text=True);r={}
 for line in out.splitlines():
  if not re.match(r'^[bcdlps-][rwxstST-]{9}\s',line):continue
  m=re.match(r'^(\S+)\s+(\d+/\d+)\s+(.*?)\s+\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}\s+(squashfs-root(?:/.*)?)$',line);assert m,line
  mode,owner,size,path=m.groups();n=path.removeprefix('squashfs-root').removeprefix('/');n,target=(n.split(' -> ',1)+[''])[:2] if ' -> ' in n else (n,'')
  device=' '.join(size.split()) if mode[0] in 'bc' else '';length=0 if device else int(size)
  assert n not in r;r[n]={'mode':mode,'owner':owner,'bytes':length,'target':target,'device':device}
 assert len(r)>100;return r
x,y=listing(old),listing(new);assert x.keys()==y.keys()
for n,a in x.items():
 b=y[n];assert a['mode']==b['mode'] and a['owner']==b['owner'] and a['target']==b['target'] and a['device']==b['device'],n
 if a['mode'][0]!='d' and n not in roles:assert a['bytes']==b['bytes'],n
expected=(d/'zuno-settings').read_bytes();h=hashlib.sha256(expected).hexdigest()
for n in roles:assert subprocess.check_output(['unsquashfs','-cat',str(new),n])==expected
for n in manifests:
 a=subprocess.check_output(['unsquashfs','-cat',str(old),n]).decode().splitlines();b=subprocess.check_output(['unsquashfs','-cat',str(new),n]).decode().splitlines()
 assert [v for v in a if not v.startswith('sha256=')]==[v for v in b if not v.startswith('sha256=')];assert 'sha256='+h in b
unchanged=sorted(n for n,r in x.items() if r['mode'][0]=='-' and n not in roles|manifests);chunks=[]
def stream(image,names):
 with tempfile.TemporaryFile() as err:
  p=subprocess.Popen(['unsquashfs','-no-wildcards','-cat',str(image),*names],stdout=subprocess.PIPE,stderr=err);sha=hashlib.sha256();size=0
  while b:=p.stdout.read(1024**2):sha.update(b);size+=len(b)
  code=p.wait();err.seek(0);message=err.read(4096).decode(errors='replace');return code,size,sha.hexdigest(),message
for i in range(0,len(unchanged),100):
 names=unchanged[i:i+100];want=sum(x[n]['bytes'] for n in names);pairs=[stream(image,names) for image in [old,new]]
 granular=not (all(v[0]==0 and v[1]==want for v in pairs) and pairs[0][2]==pairs[1][2]);per_file=[]
 if granular:
  # Hard-link output or traversal order may differ in bulk cat; per-file reads
  # still require exact known length and equal SHA256 for EVERY selected path.
  for n in names:
   pair=[stream(image,[n]) for image in [old,new]]
   assert all(v[0]==0 and v[1]==x[n]['bytes'] for v in pair),(arch,n,pair)
   assert pair[0][2]==pair[1][2],(arch,n,'file content changed')
   per_file.append({'path':n,'bytes':x[n]['bytes'],'sha256':pair[0][2]})
 chunks.append({'first':names[0],'last':names[-1],'files':len(names),'bytes':want,'verification':'per-file exact bytes/hash' if granular else 'equal known-length bulk stream','sha256':None if granular else pairs[0][2],'per_file':per_file})
sdk=Path('/var/tmp/zuno-compiler.m4-'+arch);src=sdk/'src-m152-preflight-r1/hardware-native'
for p in Path('hardware-native').iterdir():
 if p.is_file():assert (src/p.name).read_bytes()==p.read_bytes(),p
assert (sdk/'out-m152-preflight-r1/zuno-settings').read_bytes()==expected
elf=subprocess.check_output(['chroot',str(sdk),'readelf','-lW','/out-m152-preflight-r1/zuno-settings'],text=True)
loads=[z for z in elf.splitlines() if z.lstrip().startswith('LOAD ')];assert loads and 'GNU_RELRO' in elf
for z in loads:assert int(z.split()[-1],16)==4096 and not ('W' in ''.join(z.split()[6:-1]) and 'E' in ''.join(z.split()[6:-1]))
assert 'E' not in ''.join(next(z for z in elf.splitlines() if 'GNU_STACK' in z).split()[6:-1])
assert expected[:6]==b'\x7fELF\x02\x01' and int.from_bytes(expected[18:20],'little')==(183 if arch=='arm64' else 62)
base=subprocess.check_output(['unsquashfs','-cat',str(old),'usr/lib/zunoos/zuno-shell']);assert len(expected)-len(base)<=16384
assert new.stat().st_size-old.stat().st_size<=65536
for n in ['zuno-controls','zuno-update','keyboard.so','desktop-shell.so','runtime-probe','initrd.img','observer-initrd.img']:
 assert (d/n).read_bytes()==Path(f'build/m151-r6-{arch}/{n}').read_bytes(),n
for p in (d/'tools').iterdir():assert p.read_bytes()==Path(f'build/m151-r6-{arch}/tools',p.name).read_bytes()
(E/f'{arch}-root-audit.json').write_text(json.dumps({'result':'verified','exact_tree_and_mode_owner_symlinks':True,'changed_paths':sorted(roles|manifests),'unchanged_regular_files':len(unchanged),'unchanged_file_chunks':chunks,'native_bytes':len(expected),'native_growth':len(expected)-len(base),'root_bytes':new.stat().st_size,'root_growth':new.stat().st_size-old.stat().st_size,'ELF4KiB_WX_NX_RELRO':True,'compiled_source_exact':True,'retained_modules_services_packages_assets_policies':'unchanged full-file byte stream'},indent=2)+'\n');print('M152_ROOT_AUDIT_PASS',arch,len(unchanged))
