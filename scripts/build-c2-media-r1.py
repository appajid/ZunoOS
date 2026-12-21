from pathlib import Path
import subprocess,tempfile,shutil,json,hashlib,os,re,posixpath,sys
E=Path('evidence/c2-r1');revision=sys.argv[1];assert revision.startswith('r') and revision[1:].isdigit()
def run(a,**kw):
 try:return subprocess.run(a,check=True,**kw)
 except subprocess.CalledProcessError as e:
  for data in [e.stdout,e.stderr]:
   if data:print(data.decode(errors='replace') if isinstance(data,bytes) else data,flush=True)
  raise
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
for arch in ['arm64','amd64']:
 d=Path('build/c2-r1-'+arch);out=d/('media-'+revision);out.mkdir();old=Path('build/c1-r2-'+arch);assert (d/'zuno-rescue').exists()
 l=subprocess.check_output(['losetup','--find','--show','--partscan','--read-only',str(old/'install-stage.img')],text=True).strip();part=l+('p1' if arch=='amd64' else '')
 with tempfile.TemporaryDirectory() as td:
  t=Path(td);src=t/'source';root=t/'root';src.mkdir();root.mkdir();run(['mount','-o','ro',part,str(src)])
  try:
   for n in ['usr/bin','usr/sbin','usr/lib','usr/lib64','etc/zunoos','dev','proc','sys','run','tmp','work','payload','boot','usr/share/zunoos','root','var/log']: (root/n).mkdir(parents=True,exist_ok=True)
   for n,target in [('bin','usr/bin'),('sbin','usr/sbin'),('lib','usr/lib'),('lib64','usr/lib64')]: (root/n).symlink_to(target)
   files={};seen=set()
   def logical(p):
    for a,b in [('/bin/','/usr/bin/'),('/sbin/','/usr/sbin/'),('/lib/','/usr/lib/'),('/lib64/','/usr/lib64/')]:
     if p.startswith(a):return b+p[len(a):]
    return p
   def copy(p):
    p=logical(posixpath.normpath(p));assert p.startswith('/') and '..' not in Path(p).parts
    if p in seen:return
    seen.add(p);s=src/p.lstrip('/');q=root/p.lstrip('/');q.parent.mkdir(parents=True,exist_ok=True)
    if s.is_symlink():
     target=os.readlink(s);q.symlink_to(target);copy(target if target.startswith('/') else posixpath.join(posixpath.dirname(p),target));return
    assert s.is_file(),p;shutil.copy2(s,q);files[p]={'sha256':sha(s),'bytes':s.stat().st_size}
    if s.open('rb').read(4)==b'\x7fELF':
     result=subprocess.run(['chroot',str(src),'/usr/bin/ldd',p],capture_output=True,text=True)
     assert 'not found' not in result.stdout,(p,result.stdout)
     for lib in re.findall(r'(/[^\s()]+)',result.stdout):copy(lib)
   tools=['sh','bash','cat','cut','dd','df','findmnt','mount','umount','sha256sum','sync','tar','rm','mkdir','rmdir','cp','mv','chmod','chown','stat','find','sort','head','tail','wc','grep','sed','awk','cmp','od','printf','readlink','sleep','stty','truncate','uname','du','ls','touch','env','timeout','setsid','script','blockdev','blkid','udevadm']
   for n in tools:
    candidates=['/usr/bin/'+n,'/usr/sbin/'+n];p=next((p for p in candidates if (src/p.lstrip('/')).exists()),None);assert p,n;copy(p)
   for n in ['chpasswd','cryptsetup','losetup','mkfs.ext4','tune2fs','modprobe','mknod','dmsetup','e2fsck','poweroff']:
    p=next((p for p in ['/usr/sbin/'+n,'/usr/bin/'+n] if (src/p.lstrip('/')).exists()),None);assert p,n;copy(p)
   for folder in ['usr/bin','usr/sbin']:
    for p in (src/folder).glob('grub-*'):copy('/'+str(p.relative_to(src)))
   copy('/usr/bin/zuno-provision');copy('/usr/bin/zuno-install')
   copy('/usr/lib/systemd/systemd-udevd')
   for p in (src/'usr/lib/udev').iterdir():
    if p.is_file():copy('/'+str(p.relative_to(src)))
   for folder in ['usr/lib/grub','usr/share/grub','usr/lib/udev/rules.d','etc/pam.d']:
    if (src/folder).exists():shutil.copytree(src/folder,root/folder,dirs_exist_ok=True,symlinks=True)
   for p in (src/'usr/lib').glob('*/security/*.so'):copy('/'+str(p.relative_to(src)))
   for p in (src/'usr/lib').glob('*/libnss_files.so*'):copy('/'+str(p.relative_to(src)))
   for folder in ['usr/lib/modules/7.3.4-zuno-m12']:
    shutil.copytree(src/folder,root/folder,symlinks=True,ignore=shutil.ignore_patterns('build','source'))
   for n in ['zuno-provision','zuno-install','zuno-rescue']:
    shutil.copy2(d/n,root/'usr/bin'/n);files['/usr/bin/'+n]={'sha256':sha(d/n),'bytes':(d/n).stat().st_size,'provenance':'C2 native build; inherited ABI dependency closure'}
   for n in ['vmlinuz','initrd.img']:shutil.copy2(old/n,root/'boot'/n)
   shutil.copy2('rescue/init.sh',root/'usr/sbin/zuno-rescue-init');(root/'usr/sbin/zuno-rescue-init').chmod(0o755)
   shutil.copy2('rescue/operator.txt',root/'usr/share/zunoos/rescue-operator.txt');shutil.copy2('provisioning/README.txt',root/'usr/share/zunoos/provisioning.txt')
   (root/'etc/zunoos/rescue-arch').write_text(arch+'\n');template=d/'install-template.img';layout=json.loads((E/(arch+'-corrected-template.json')).read_text());pin=layout['template_sha256'];assert sha(template)==pin;(root/'etc/zunoos/install-source.pin').write_text(arch+' '+pin+'\n')
   (root/'etc/passwd').write_text('root:x:0:0:root:/root:/bin/sh\n');(root/'etc/group').write_text('root:x:0:\n');(root/'etc/shadow').write_text('root:!*:20000:0:99999:7:::\n');(root/'etc/shadow').chmod(0o600);(root/'etc/nsswitch.conf').write_text('passwd: files\ngroup: files\nshadow: files\n')
   for p in ['etc/login.defs','etc/ld.so.cache']:
    if (src/p).exists():shutil.copy2(src/p,root/p)
   # Validate the explicit dependency closure before media assembly.
   for p in ['zuno-provision','zuno-install','zuno-rescue','cryptsetup','grub-install']:
    location='/usr/bin/'+p if (root/'usr/bin'/p).exists() else '/usr/sbin/'+p
    result=run(['chroot',str(root),location,'--help'],capture_output=True) if p=='cryptsetup' else subprocess.run(['chroot',str(root),location],capture_output=True)
    assert 'error while loading shared libraries' not in result.stderr.decode(errors='replace'),p
   image=out/'rescue.img';assert not image.exists()
   with image.open('xb') as f:f.truncate(3584*1024**2)
   layout='label: gpt\nunit: sectors\n\nstart=2048,size=2048,type=21686148-6449-6E6F-744E-656564454649,name=C2BIOS\nstart=4096,size=131072,type=C12A7328-F81F-11D2-BA4B-00A0C93EC93B,name=C2EFI\nstart=135168,size=655360,type=0FC63DAF-8483-4772-8E79-3D69D8477DE4,name=C2ROOT\nstart=790528,type=0FC63DAF-8483-4772-8E79-3D69D8477DE4,name=C2PAYLOAD\n'
   run(['sfdisk',str(image)],input=layout.encode(),stdout=subprocess.DEVNULL)
   ml=subprocess.check_output(['losetup','--find','--show','--partscan',str(image)],text=True).strip();m=t/'media';m.mkdir();efi=t/'efi';efi.mkdir();payload=t/'payload';payload.mkdir()
   try:
    run(['mkfs.vfat','-F32',ml+'p2'],stdout=subprocess.DEVNULL);run(['mkfs.ext4','-q','-F','-m0','-L','C2ROOT','-d',str(root),ml+'p3']);run(['mkfs.ext4','-q','-F','-m0','-L','C2PAYLOAD',ml+'p4'])
    run(['mount',ml+'p3',str(m)]);run(['mount',ml+'p2',str(efi)]);run(['mount',ml+'p4',str(payload)])
    try:
     run(['cp','--sparse=always',str(template),str(payload/'install-template.img')]);assert sha(payload/'install-template.img')==pin
     uuid=subprocess.check_output(['blkid','-s','UUID','-o','value',ml+'p3'],text=True).strip();console='ttyAMA0' if arch=='arm64' else 'ttyS0';(m/'boot/grub').mkdir(exist_ok=True)
     (m/'boot/grub/grub.cfg').write_text(f'set timeout=0\nset default=0\nserial --speed=115200\nterminal_input console serial\nterminal_output console serial\nmenuentry "ZunoOS independent rescue" {{\n search --fs-uuid --set=root {uuid}\n linux /boot/vmlinuz root=UUID={uuid} ro rootfstype=ext4 console={console} init=/usr/sbin/zuno-rescue-init loglevel=4\n initrd /boot/initrd.img\n}}\n')
     if arch=='amd64':run(['grub-install','--target=i386-pc','--directory='+str(src/'usr/lib/grub/i386-pc'),'--boot-directory='+str(m/'boot'),'--recheck',ml],capture_output=True)
     else:run(['grub-install','--target=arm64-efi','--directory='+str(src/'usr/lib/grub/arm64-efi'),'--efi-directory='+str(efi),'--boot-directory='+str(m/'boot'),'--removable','--no-nvram','--recheck'],capture_output=True)
     run(['sync','-f',str(m)]);run(['sync','-f',str(payload)])
     inventory={str(p.relative_to(m)):{'bytes':p.stat().st_size,'sha256':sha(p),'mode':p.stat().st_mode&511} for p in sorted(m.rglob('*')) if p.is_file() and not p.is_symlink()};(E/(arch+'-media-'+revision+'-files.json')).write_text(json.dumps(inventory,indent=2)+'\n')
     used=subprocess.check_output(['du','-sm',str(m)],text=True).strip();packages=subprocess.check_output(['chroot',str(src),'/usr/bin/dpkg-query','-W','-f=${Package} ${Version}\n'],text=True)
     (E/(arch+'-inherited-package-versions.txt')).write_text(packages)
    finally:
     for p in [payload,efi,m]:run(['umount',str(p)])
   finally:run(['losetup','-d',ml])
   image.chmod(0o444)
   for n,size,label,fs in [('work.img',16*1024**3,'ZUNOWORK','ext4'),('unsupported.img',64*1024**2,'C2FAT','vfat')]:
    q=out/n;assert not q.exists()
    with q.open('xb') as f:f.truncate(size)
    run(['mkfs.ext4','-q','-F','-m0','-L',label,str(q)] if fs=='ext4' else ['mkfs.vfat','-F32','-n',label,str(q)],stdout=subprocess.DEVNULL)
   for n in ['installed.img','recovered.img']:
    with (out/('export-'+n)).open('xb') as f:f.truncate(2756*1024**2)
   (E/(arch+'-media-'+revision+'.json')).write_text(json.dumps({'result':'assembled; independent runtime qualification pending','media_sha256':sha(image),'media_bytes':image.stat().st_size,'profile':str(out),'media_allocated_bytes':image.stat().st_blocks*512,'rescue_root_used_MiB':int(used.split()[0]),'builder_grub_version':subprocess.check_output(['grub-install','--version'],text=True).strip(),'template_sha256':pin,'closure_files':files,'tools':{n:sha(d/n) for n in ['zuno-install','zuno-provision','zuno-rescue']},'no_host_share_required':True,'QA_agent_included':False,'standalone_firmware_boot':True,'build_source_curated_stage_only':'retained C1 stage read-only at build time, not attached during runtime','inherited_package_list':'superset source package versions, not installed package database in minimized media'},indent=2)+'\n');print('C2_MEDIA_BUILT',arch,flush=True)
  finally:run(['umount',str(src)]);run(['losetup','-d',l])
