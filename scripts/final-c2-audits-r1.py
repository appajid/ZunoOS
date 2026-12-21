from pathlib import Path
import json,hashlib,subprocess,tempfile,time,sys,os
E=Path('evidence/c2-r1');revision=sys.argv[1];records={}
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def run(a,**kw):return subprocess.run(a,check=True,**kw)
for a in ['arm64','amd64']:
 d=Path('build/c2-r1-'+a);sdk=Path('/var/tmp/zuno-compiler.m4-'+a);rows={}
 for source in ['installer/src/main.rs','provisioning/main.cpp','rescue/src/main.rs','rescue/Cargo.toml','rescue/Cargo.lock']:
  assert Path(source).read_bytes()==(sdk/'src-c2-r2'/source).read_bytes();rows[source]=sha(Path(source))
 for name,inside in [('zuno-install','/src-c2-r2/installer/target/release/zuno-install'),('zuno-provision','/out-c2-r2/zuno-provision'),('zuno-rescue','/src-c2-r2/rescue/target/release/zuno-rescue')]:
  assert sha(d/name)==sha(sdk/inside.lstrip('/'));elf=subprocess.check_output(['chroot',str(sdk),'readelf','-W','-h','-l','-d',inside],text=True);assert 'DYN (Position-Independent Executable file)' in elf and 'GNU_RELRO' in elf and 'BIND_NOW' in elf
  assert all('RWE' not in line for line in elf.splitlines() if 'LOAD' in line or 'GNU_STACK' in line)
  if a=='arm64':assert max(int(line.split()[-1],16) for line in elf.splitlines() if line.strip().startswith('LOAD'))<=4096
  (E/(a+'-'+name+'-elf.txt')).write_text(elf)
 media=json.loads((E/(a+'-media-'+revision+'.json')).read_text());profile=d/('media-'+revision);loop=subprocess.check_output(['losetup','--find','--show','--read-only','--partscan',str(profile/'rescue.img')],text=True).strip()
 try:
  with tempfile.TemporaryDirectory() as td:
   root=Path(td);run(['mount','-o','ro,noload',loop+'p3',td])
   try:
    for name in ['zuno-install','zuno-provision','zuno-rescue']:assert sha(root/'usr/bin'/name)==sha(d/name)==media['tools'][name]
    assert (root/'usr/sbin/zuno-rescue-init').read_bytes()==Path('rescue/init.sh').read_bytes();assert (root/'usr/share/zunoos/rescue-operator.txt').read_bytes()==Path('rescue/operator.txt').read_bytes()
    expected=json.loads((E/(a+'-media-'+revision+'-files.json')).read_text())
    for n,r in expected.items():assert sha(root/n)==r['sha256'] and (root/n).stat().st_mode&511==r['mode'],n
    for n in media['closure_files']:assert sha(root/n.lstrip('/'))==media['closure_files'][n]['sha256'],n
    assert not any('abqa' in str(p) or 'c1-admission' in str(p) for p in root.rglob('*'))
    assert (root/'etc/shadow').read_text().startswith('root:!*:')
   finally:run(['umount',td])
 finally:run(['losetup','-d',loop])
 print('C2_MEDIA_COMPONENTS_PASS',a,flush=True);end=time.monotonic()+18000
 for case in ['normal','cold']:
  while not (E/(a+'-'+case+'-'+revision+'-runtime.json')).exists():assert time.monotonic()<end;time.sleep(2)
  run(['python3','scripts/audit-c2-state-r1.py',a,case,revision])
 records[a]={'result':'verified native source/output identity, ELF hardening, ordinary rescue file inventory/closure and read-only stopped-state audits','sources':rows,'rescue_tool_bytes':(d/'zuno-rescue').stat().st_size,'media_root_used_MiB':media['rescue_root_used_MiB'],'no_QA_agent_or_fixture_credential':True,'desktop_roots_unchanged_C1_ordinary_squashfs_files':True}
(E/'component-state-audit.json').write_text(json.dumps({'result':'verified','architectures':records},indent=2)+'\n')
assert not subprocess.check_output(['losetup','-a'],text=True).strip();assert not any(p.startswith('/var/tmp/zuno-compiler.') for p in subprocess.check_output(['findmnt','-rn','-o','TARGET'],text=True).splitlines())
run(['sync']);run(['mount','-o','remount,ro','/']);assert 'ro' in subprocess.check_output(['findmnt','-nr','-o','OPTIONS','/'],text=True).strip().split(',')
(E/'compiler-final-clean.json').write_text(json.dumps({'result':'verified before shutdown','loops_detached':True,'SDK_mounts_absent':True,'root_readonly':True},indent=2)+'\n');run(['sync']);run(['poweroff','-f'])
