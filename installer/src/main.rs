//! Offline regular-file installer. No physical-device or in-place target support.
use std::{env,fs::{self,File,OpenOptions},io::{Read,Write,Seek,SeekFrom},os::{fd::FromRawFd,unix::{fs::{OpenOptionsExt,PermissionsExt,MetadataExt},ffi::OsStrExt,io::AsRawFd}},path::{Path,PathBuf},process::{Command,Stdio}};
unsafe extern "C" { fn geteuid()->u32; fn linkat(oldfd:i32,oldpath:*const std::ffi::c_char,newfd:i32,newpath:*const std::ffi::c_char,flags:i32)->i32; fn setrlimit(resource:u32,limit:*const u64)->i32; fn prctl(option:i32,...)->i32; fn fcntl(fd:i32,cmd:i32,...)->i32; fn flock(fd:i32,op:i32)->i32; fn explicit_bzero(p:*mut u8,n:usize); }
mod desktop_storage;
mod boot_uuid;
type R<T> = Result<T,String>;
fn run(p:&str,a:&[&str])->R<String>{let o=Command::new(p).args(a).env_clear().env("PATH","/usr/sbin:/usr/bin:/sbin:/bin").env("LC_ALL","C").output().map_err(|_|format!("cannot execute {p}"))?;if !o.status.success(){return Err(format!("{p} failed ({})",o.status));}Ok(String::from_utf8_lossy(&o.stdout).trim().into())}
fn feed(p:&str,a:&[&str],secret:&[u8])->R<()> {let mut c=Command::new(p).args(a).env_clear().env("PATH","/usr/sbin:/usr/bin:/sbin:/bin").env("LC_ALL","C").stdin(Stdio::piped()).stdout(Stdio::null()).stderr(Stdio::null()).spawn().map_err(|_|"secret operation spawn failed")?;let w=c.stdin.take().unwrap().write_all(secret);let s=c.wait().map_err(|_|"secret operation wait failed")?;if w.is_err()||!s.success(){Err("secret operation failed".into())}else{Ok(())}}
struct Secret(Vec<u8>);impl Drop for Secret {fn drop(&mut self){unsafe{explicit_bzero(self.0.as_mut_ptr(),self.0.len())}}}
fn secret(fd:i32)->R<Secret>{let f=unsafe{File::from_raw_fd(fd)};let mut b=Secret(vec![]);f.take(4097).read_to_end(&mut b.0).map_err(|_|"credential descriptor unreadable")?;if !(16..=4096).contains(&b.0.len()) || b.0.contains(&0) || b.0.contains(&b'\n'){return Err("credential must be 16..4096 non-NUL bytes without newline".into());}Ok(b)}
fn login_credential(value:&[u8])->R<()> {
 if !(16..=128).contains(&value.len()) || !value.iter().all(|b|(32..=126).contains(b)){return Err("desktop password must be 16..128 printable English keyboard bytes".into());}Ok(())
}
fn arch(a:&str)->R<()>{if matches!(a,"arm64"|"amd64"){Ok(())}else{Err("unsupported architecture".into())}}
fn hash(s:&str)->R<()>{if s.len()==64&&s.bytes().all(|c|c.is_ascii_hexdigit()&&!c.is_ascii_uppercase()){Ok(())}else{Err("invalid trusted SHA256".into())}}
fn partial_path(p:&Path)->PathBuf {let mut name=p.as_os_str().to_os_string();name.push(".partial");PathBuf::from(name)}
// Publish the held inode, never a pathname an external actor could replace.
// linkat fails if destination exists; there is no replacement/rename fallback.
fn publish(f:&File,partial:&Path,dst:&Path)->R<()> {
 let held=f.metadata().map_err(|_|"held image metadata")?;let named=fs::symlink_metadata(partial).map_err(|_|"partial image disappeared")?;
 if !named.is_file()||named.dev()!=held.dev()||named.ino()!=held.ino()||named.nlink()!=1{return Err("partial image identity changed".into());}
 f.sync_all().map_err(|_|"image final sync failed")?;
 let directory=File::open(dst.parent().ok_or("destination parent missing")?).map_err(|_|"destination directory open failed")?;
 directory.sync_all().map_err(|_|"prepublication directory sync failed")?;
 let destination=std::ffi::CString::new(dst.as_os_str().as_bytes()).map_err(|_|"invalid destination")?;
 if unsafe{linkat(f.as_raw_fd(),b"\0".as_ptr().cast(),-100,destination.as_ptr(),0x1000)}!=0{return Err("exclusive publication failed; partial retained".into());}
 directory.sync_all().map_err(|_|"published image directory sync failed; inspect final path")?;
 let named=fs::symlink_metadata(partial).map_err(|_|"published image exists; partial cleanup unavailable")?;
 if named.dev()!=held.dev()||named.ino()!=held.ino(){return Err("published image exists; partial identity changed".into());}
 fs::remove_file(partial).map_err(|_|"published image exists; partial cleanup failed")?;
 directory.sync_all().map_err(|_|"publication cleanup directory sync failed; inspect final path")?;Ok(())
}
fn target(p:&Path)->R<()> {if !p.is_absolute()||p.components().any(|c|matches!(c,std::path::Component::ParentDir|std::path::Component::CurDir)){return Err("absolute canonical target required".into());}let parent=p.parent().ok_or("target parent missing")?;if fs::canonicalize(parent).map_err(|_|"target directory missing")?!=parent{return Err("symlink target directory refused".into());}if fs::symlink_metadata(p).is_ok(){return Err("existing destination refused".into());}if fs::symlink_metadata(partial_path(p)).is_ok(){return Err("unfinished .partial image exists; choose a new destination".into());}if p.extension().is_none_or(|x|x!="img"){return Err("virtual .img target required".into());}Ok(())}
fn digest(p:&str)->R<String>{Ok(run("/usr/bin/sha256sum",&[p])?.split_whitespace().next().ok_or("missing digest")?.into())}
fn uuid()->R<String>{Ok(fs::read_to_string("/proc/sys/kernel/random/uuid").map_err(|_|"uuid unavailable")?.trim().into())}
fn crc32(b:&[u8])->u32{let mut c=!0u32;for x in b{c^=*x as u32;for _ in 0..8{c=(c>>1)^if c&1!=0{0xedb88320}else{0};}}!c}
fn guid(s:&str)->R<[u8;16]>{let h=s.replace('-',"");if h.len()!=32{return Err("invalid UUID".into());}let mut b=[0u8;16];for (i,v) in b.iter_mut().enumerate(){*v=u8::from_str_radix(&h[i*2..i*2+2],16).map_err(|_|"invalid UUID hex")?;}b[..4].reverse();b[4..6].reverse();b[6..8].reverse();Ok(b)}
fn fresh_gpt(f:&mut File,len:u64)->R<()> {
 let mut h=[0u8;512];f.seek(SeekFrom::Start(512)).map_err(|_|"GPT seek")?;f.read_exact(&mut h).map_err(|_|"GPT read")?;
 if &h[..8]!=b"EFI PART"||u32::from_le_bytes(h[12..16].try_into().unwrap())!=92||u32::from_le_bytes(h[80..84].try_into().unwrap())!=128||u32::from_le_bytes(h[84..88].try_into().unwrap())!=128{return Err("unsupported GPT geometry".into());}
 let mut entries=vec![0u8;16384];f.seek(SeekFrom::Start(1024)).map_err(|_|"GPT entries seek")?;f.read_exact(&mut entries).map_err(|_|"GPT entries read")?;
 if crc32(&entries)!=u32::from_le_bytes(h[88..92].try_into().unwrap()){return Err("GPT entries checksum".into());}
 let mut count=0;for e in entries.chunks_exact_mut(128){if e[..16].iter().any(|b|*b!=0){e[16..32].copy_from_slice(&guid(&uuid()?)?);count+=1;}}if count!=6{return Err("expected six partitions".into());}
 let diskid=guid(&uuid()?)?;let ec=crc32(&entries).to_le_bytes();
 for off in [512,len-512]{let mut header=[0u8;512];f.seek(SeekFrom::Start(off)).map_err(|_|"GPT seek")?;f.read_exact(&mut header).map_err(|_|"GPT read")?;if &header[..8]!=b"EFI PART"{return Err("GPT backup missing".into());}let eoff=u64::from_le_bytes(header[72..80].try_into().unwrap())*512;if eoff>len-16384{return Err("GPT entry bounds".into());}header[56..72].copy_from_slice(&diskid);header[88..92].copy_from_slice(&ec);header[16..20].fill(0);let hc=crc32(&header[..92]).to_le_bytes();header[16..20].copy_from_slice(&hc);f.seek(SeekFrom::Start(eoff)).map_err(|_|"GPT entries seek")?;f.write_all(&entries).map_err(|_|"GPT entries write")?;f.seek(SeekFrom::Start(off)).map_err(|_|"GPT header seek")?;f.write_all(&header).map_err(|_|"GPT header write")?;}
 f.sync_all().map_err(|_|"GPT sync failed")?;Ok(())
}
fn fresh_fat_id(f:&mut File)->R<()> {
 let start=2*1024*1024u64;let mut boot=[0u8;512];f.seek(SeekFrom::Start(start)).map_err(|_|"EFI seek")?;f.read_exact(&mut boot).map_err(|_|"EFI read")?;
 let sector=u16::from_le_bytes(boot[11..13].try_into().unwrap());let backup=u16::from_le_bytes(boot[50..52].try_into().unwrap());let reserved=u16::from_le_bytes(boot[14..16].try_into().unwrap());
 if sector!=512||&boot[82..90]!=b"FAT32   "||backup==0||backup>=reserved||boot[510..512]!=[0x55,0xaa]{return Err("EFI FAT32 geometry refused".into());}
 let id=guid(&uuid()?)?;for off in [start,start+backup as u64*512]{f.seek(SeekFrom::Start(off+67)).map_err(|_|"EFI ID seek")?;f.write_all(&id[..4]).map_err(|_|"EFI ID write")?;}f.sync_all().map_err(|_|"EFI ID sync")?;Ok(())
}
fn private(p:&Path)->R<()> {fs::create_dir(p).map_err(|_|"private directory create failed")?;fs::set_permissions(p,fs::Permissions::from_mode(0o700)).map_err(|_|"private directory permission failed")?;Ok(())}
struct Cleanup{base:PathBuf,root:PathBuf,loopdev:String,map:String,mounted:bool}
impl Drop for Cleanup{fn drop(&mut self){if self.mounted{let _=run("/usr/bin/umount",&[self.root.to_str().unwrap()]);}if !self.map.is_empty(){let _=run("/usr/sbin/cryptsetup",&["close",&self.map]);}if !self.loopdev.is_empty(){let _=run("/usr/sbin/losetup",&["-d",&self.loopdev]);}let _=fs::remove_dir(&self.root);for n in ["efi","boot"]{let p=self.base.join(n);let _=run("/usr/bin/umount",&[p.to_str().unwrap()]);let _=fs::remove_dir(p);}for n in ["recovery","seed.tar","header"]{let _=fs::remove_file(self.base.join(n));}let _=fs::remove_dir(&self.base);}}
fn install(a:&[String])->R<()> {
 if unsafe{geteuid()}!=0{return Err("root required".into());}let desktop = a.len()==7 && a[6]=="--desktop-storage";if (a.len()!=6 && !desktop)||a[5]!="--erase-new-virtual-disk"{return Err("usage: install SOURCE NEW.img ARCH TRUSTED_SHA256 --erase-new-virtual-disk [--desktop-storage]; secret FDs 3/4/5 required".into());}
 let descriptors_present=[3,4,5].iter().all(|fd|unsafe{fcntl(*fd,1)}>=0);if descriptors_present{for fd in [3,4,5]{if unsafe{fcntl(fd,2,1)}<0{return Err("credential descriptor protection failed".into());}}}
 arch(&a[3])?;if (cfg!(target_arch="aarch64") && a[3]!="arm64") || (cfg!(target_arch="x86_64") && a[3]!="amd64"){return Err("installer target architecture mismatch".into());}hash(&a[4])?;let dst=Path::new(&a[2]);target(dst)?;let pin=OpenOptions::new().read(true).custom_flags(if cfg!(target_arch="aarch64"){0x8000}else{0x20000}).open("/etc/zunoos/install-source.pin").map_err(|_|"trusted installation pin missing")?;let pm=pin.metadata().map_err(|_|"pin metadata failed")?;if !pm.is_file()||pm.uid()!=0||pm.mode()&0o022!=0{return Err("trusted installation pin permissions".into());}let mut expected_pin=String::new();pin.take(256).read_to_string(&mut expected_pin).map_err(|_|"pin read failed")?;if expected_pin!=format!("{} {}\n",a[3],a[4]){return Err("trusted installation pin mismatch".into());}if fs::symlink_metadata(dst.with_extension("luks-header")).is_ok(){return Err("existing header backup refused".into());}
 let mut source=OpenOptions::new().read(true).custom_flags(if cfg!(target_arch="aarch64"){0x8000}else{0x20000}).open(&a[1]).map_err(|_|"source open refused")?;
 if run("/usr/bin/findmnt",&["-n","-o","FSTYPE","-T",dst.parent().unwrap().to_str().unwrap()])?!="ext4"{return Err("unsupported destination filesystem; only ext4 regular images are qualified".into());}
 let m=source.metadata().map_err(|_|"source stat failed")?;if !m.is_file()||m.len()!=desktop_storage::FACTORY_BYTES{return Err("source geometry refused".into());}let free=run("/usr/bin/df",&["-B1","--output=avail",dst.parent().unwrap().to_str().unwrap()])?;let available:u64=free.lines().last().ok_or("free space unavailable")?.trim().parse().map_err(|_|"free space parse")?;let output_bytes=if desktop {desktop_storage::DESKTOP_BYTES} else {m.len()};if available<output_bytes+32*1024*1024+boot_uuid::SIZE{return Err("insufficient target filesystem space".into());}if !descriptors_present{return Err("credential descriptors 3/4/5 required".into());}
 let fdpath=format!("/proc/{}/fd/{}",std::process::id(),source.as_raw_fd());if digest(&fdpath)?!=a[4]{return Err("source digest mismatch".into());}
 source.seek(SeekFrom::Start(524288)).map_err(|_|"source identity seek failed")?;let mut marker=[0u8;64];source.read_exact(&mut marker).map_err(|_|"source identity read failed")?;let expected=format!("ZUNO_INSTALL_M12 arch={}\n",a[3]);if !marker.starts_with(expected.as_bytes()){return Err("source architecture mismatch".into());}source.seek(SeekFrom::Start(0)).map_err(|_|"source reset failed")?;
 let user=secret(3)?;let recovery=secret(4)?;let password=secret(5)?;login_credential(&password.0)?;if user.0==recovery.0||user.0==password.0||recovery.0==password.0{return Err("three independent credentials required".into());}
 // Creation is exclusive and happens only after all non-destructive checks.

 let partial=partial_path(dst);let mut output=OpenOptions::new().read(true).write(true).create_new(true).mode(0o600).open(&partial).map_err(|_|"exclusive target create failed")?;
 if unsafe{flock(output.as_raw_fd(),2|4)}!=0{return Err("target lock failed".into());}
 output.set_len(m.len()).map_err(|_|"target allocation failed")?;let mut chunk=vec![0u8;1024*1024];loop{let n=source.read(&mut chunk).map_err(|_|"copy read failed")?;if n==0{break;}if chunk[..n].iter().all(|b|*b==0){output.seek(SeekFrom::Current(n as i64)).map_err(|_|"sparse seek failed")?;}else{output.write_all(&chunk[..n]).map_err(|_|"copy write failed")?;}}output.sync_all().map_err(|_|"copy sync failed")?;let outfdpath=format!("/proc/{}/fd/{}",std::process::id(),output.as_raw_fd());if digest(&outfdpath)?!=a[4]{return Err("copy readback mismatch; partial target retained".into());}
 let base=PathBuf::from(format!("/run/zuno-install-{}",std::process::id()));private(&base)?;let root=base.join("state");private(&root)?;let seed=base.join("seed.tar");
 let mut guard=Cleanup{base:base.clone(),root:root.clone(),loopdev:String::new(),map:String::new(),mounted:false};
 // Fresh GUIDs avoid aliasing identities from cloned installation media.
 println!("M12_INSTALL_PHASE copy_verified");if desktop {desktop_storage::expand(&output)?;}fresh_gpt(&mut output,output_bytes)?;fresh_fat_id(&mut output)?;
 let new_boot_id=boot_uuid::stage(&output,dst.parent().unwrap())?;
 run("/usr/sbin/modprobe",&["loop"])?;run("/usr/sbin/modprobe",&["dm_crypt"])?;
 guard.loopdev=run("/usr/sbin/losetup",&["--find","--show","--partscan",&outfdpath])?;let part=format!("{}p6",guard.loopdev);
 boot_uuid::ready(&guard.loopdev,new_boot_id)?;

 let boot=base.join("boot");let efi=base.join("efi");private(&boot)?;private(&efi)?;run("/usr/bin/mount",&[&format!("{}p3",guard.loopdev),boot.to_str().unwrap()])?;run("/usr/bin/mount",&[&format!("{}p2",guard.loopdev),efi.to_str().unwrap()])?;
 if a[3]=="amd64"{run("/usr/sbin/grub-install",&["--target=i386-pc",&format!("--boot-directory={}",boot.display()),"--recheck",&guard.loopdev])?;}else{run("/usr/sbin/grub-install",&["--target=arm64-efi",&format!("--efi-directory={}",efi.display()),&format!("--boot-directory={}",boot.display()),"--removable","--no-nvram","--recheck"])?;}
 run("/usr/bin/umount",&[efi.to_str().unwrap()])?;run("/usr/bin/umount",&[boot.to_str().unwrap()])?;fs::remove_dir(efi).map_err(|_|"efi scratch cleanup")?;fs::remove_dir(boot).map_err(|_|"boot scratch cleanup")?;

 run("/usr/bin/mount",&[&part,root.to_str().unwrap()])?;guard.mounted=true;
 run("/usr/bin/tar",&["-C",root.to_str().unwrap(),"-cf",seed.to_str().unwrap(),"."])?;run("/usr/bin/umount",&[root.to_str().unwrap()])?;guard.mounted=false;
 // Remove copied plaintext seed remnants before creating the encrypted volume.
 run("/usr/bin/dd",&["if=/dev/zero",&format!("of={part}"),"bs=1M","count=512","conv=fsync","status=none"])?;
 feed("/usr/sbin/cryptsetup",&["luksFormat","--type","luks2","--batch-mode","--cipher","aes-xts-plain64","--key-size","512","--pbkdf","argon2id","--pbkdf-memory","65536","--pbkdf-parallel","2","--iter-time","1000","--key-file","-",&part],&user.0)?;
 guard.map=format!("zuno-install-{}",std::process::id());feed("/usr/sbin/cryptsetup",&["open","--key-file","-",&part,&guard.map],&user.0)?;
 // Credential files exist only in private tmpfs scratch and are removed before return.
 let key=base.join("recovery");let mut k=OpenOptions::new().create_new(true).write(true).mode(0o600).open(&key).map_err(|_|"recovery scratch failed")?;k.write_all(&recovery.0).map_err(|_|"recovery write failed")?;drop(k);
 let add=feed("/usr/sbin/cryptsetup",&["luksAddKey","--pbkdf","argon2id","--pbkdf-memory","65536","--pbkdf-parallel","2","--iter-time","1000","--key-file","-",&part,key.to_str().unwrap()],&user.0);let _=fs::remove_file(key);add?;
 println!("M12_INSTALL_PHASE encryption_and_recovery_created");let mapper=format!("/dev/mapper/{}",guard.map);run("/usr/sbin/mkfs.ext4",&["-q","-F","-m","0","-L","ZUNOSTATE",&mapper])?;
 run("/usr/bin/mount",&[&mapper,root.to_str().unwrap()])?;guard.mounted=true;run("/usr/bin/tar",&["-C",root.to_str().unwrap(),"-xf",seed.to_str().unwrap()])?;
 let identity=root.join("identity");private(&identity)?;let mid=uuid()?.replace('-' ,"");fs::write(identity.join("machine-id"),format!("{mid}\n")).map_err(|_|"identity write failed")?;
 let shadow=fs::read_to_string(root.join("initial-shadow")).map_err(|_|"shadow seed missing")?;let shadowpath=identity.join("shadow");fs::write(&shadowpath,shadow).map_err(|_|"shadow write failed")?;fs::set_permissions(&shadowpath,fs::Permissions::from_mode(0o600)).map_err(|_|"shadow permissions failed")?;
 // chpasswd -R needs account files. Seed is fixed/root owned; no arbitrary username.
 let etc=root.join("etc");private(&etc)?;fs::write(etc.join("passwd"),fs::read(root.join("initial-passwd")).map_err(|_|"passwd seed missing")?).map_err(|_|"passwd scratch failed")?;fs::write(etc.join("shadow"),fs::read(&shadowpath).map_err(|_|"shadow read failed")?).map_err(|_|"shadow scratch failed")?;
 let mut line=Secret(b"zuno:".to_vec());line.0.extend(&password.0);line.0.push(b'\n');feed("/usr/sbin/chpasswd",&["-P",root.to_str().unwrap()],&line.0)?;
 let changed=fs::read(etc.join("shadow")).map_err(|_|"provisioned shadow missing")?;fs::write(&shadowpath,changed).map_err(|_|"shadow finalize failed")?;run("/usr/bin/rm",&["-r",etc.to_str().unwrap()])?;
 for p in ["initial-shadow","initial-passwd"]{fs::remove_file(root.join(p)).map_err(|_|"seed credential cleanup failed")?;}
 let backup=dst.with_extension("luks-header");let private_header=base.join("header");run("/usr/sbin/cryptsetup",&["luksHeaderBackup",&part,"--header-backup-file",private_header.to_str().unwrap()])?;let mut external=OpenOptions::new().write(true).create_new(true).mode(0o600).open(&backup).map_err(|_|"exclusive header backup create failed")?;std::io::copy(&mut File::open(&private_header).map_err(|_|"header read failed")?,&mut external).map_err(|_|"header copy failed")?;external.sync_all().map_err(|_|"header sync failed")?;fs::remove_file(private_header).map_err(|_|"header scratch cleanup failed")?;
 let named=fs::symlink_metadata(&partial).map_err(|_|"partial target disappeared")?;let held=output.metadata().map_err(|_|"held target metadata")?;if !named.is_file()||named.dev()!=held.dev()||named.ino()!=held.ino(){return Err("target identity changed".into());}
 fs::write(root.join("installation-complete"),format!("zunoos-m12\narch={}\nmachine-id={mid}\n",a[3])).map_err(|_|"completion write failed")?;
 run("/usr/bin/sync",&["-f",root.to_str().unwrap()])?;run("/usr/bin/umount",&[root.to_str().unwrap()])?;guard.mounted=false;
 run("/usr/sbin/cryptsetup",&["close",&guard.map])?;guard.map.clear();run("/usr/sbin/losetup",&["-d",&guard.loopdev])?;guard.loopdev.clear();fs::remove_file(seed).map_err(|_|"seed cleanup failed")?;drop(guard);if base.exists(){return Err("scratch cleanup incomplete".into());}
 println!("M12_INSTALL_PHASE state_finalized");publish(&output,&partial,dst)?;println!("M12_INSTALL_COMPLETE arch={} machine_id={mid}",a[3]);Ok(())
}
fn main(){let limits=[0u64;2];if unsafe{setrlimit(4,limits.as_ptr())}!=0||unsafe{prctl(4,0usize)}!=0{eprintln!("M12_INSTALL_REFUSED credential process protection failed");std::process::exit(1)}let a:Vec<String>=env::args().skip(1).collect();let r=if a.first().is_some_and(|s|s=="install"){install(&a)}else{Err("expected install; only new regular-file virtual disks are supported".into())};if let Err(e)=r{eprintln!("M12_INSTALL_REFUSED {e}");std::process::exit(1)}}
#[cfg(test)]mod tests{use super::*;#[test]fn gpt_crc(){assert_eq!(crc32(b"123456789"),0xcbf43926);assert_eq!(guid("00112233-4455-6677-8899-aabbccddeeff").unwrap(),[0x33,0x22,0x11,0,0x55,0x44,0x77,0x66,0x88,0x99,0xaa,0xbb,0xcc,0xdd,0xee,0xff]);assert!(guid("broken").is_err());}#[test]fn arch_guard(){assert!(arch("amd64").is_ok());assert!(arch("arm64").is_ok());assert!(arch("x86").is_err());}#[test]fn digest_guard(){assert!(hash(&"a".repeat(64)).is_ok());assert!(hash(&"A".repeat(64)).is_err());assert!(hash("00").is_err());}#[test]fn target_guard(){assert!(target(Path::new("/dev/null")).is_err());assert!(target(Path::new("relative.img")).is_err());assert!(target(Path::new("/tmp/../tmp/x.img")).is_err());}#[test]fn no_existing_destination(){let p=env::temp_dir().join(format!("m12-test-{}.img",std::process::id()));fs::write(&p,b"preserve").unwrap();assert!(target(&p).is_err());assert_eq!(fs::read(&p).unwrap(),b"preserve");fs::remove_file(p).unwrap();}}

#[cfg(test)]mod credential_tests {use super::*;#[test]fn desktop_boundary(){assert!(login_credential(&vec![b'a';16]).is_ok());assert!(login_credential(&vec![b'a';128]).is_ok());for n in [0,15,129,4096]{assert!(login_credential(&vec![b'a';n]).is_err());}for b in [0,10,31,127,255]{let mut v=vec![b'a';20];v[4]=b;assert!(login_credential(&v).is_err());}}}

#[cfg(test)]mod publication_tests {use super::*;
 fn paths(tag:&str)->(PathBuf,PathBuf){let d=env::temp_dir().join(format!("a32-{}-{}",std::process::id(),tag));fs::create_dir(&d).unwrap();(d.join("new.img"),d)}
 #[test]fn stale_partial_refused(){let(dst,d)=paths("stale");fs::write(partial_path(&dst),b"unfinished").unwrap();assert!(target(&dst).is_err());assert!(!dst.exists());fs::remove_dir_all(d).unwrap();}
 #[test]fn publishes_only_held_inode(){let(dst,d)=paths("good");let p=partial_path(&dst);let mut f=OpenOptions::new().read(true).write(true).create_new(true).open(&p).unwrap();f.write_all(b"complete").unwrap();publish(&f,&p,&dst).unwrap();assert_eq!(fs::read(&dst).unwrap(),b"complete");assert!(!p.exists());fs::remove_dir_all(d).unwrap();}
 #[test]fn destination_race_preserved(){let(dst,d)=paths("race");let p=partial_path(&dst);let f=OpenOptions::new().read(true).write(true).create_new(true).open(&p).unwrap();fs::write(&dst,b"preserve existing").unwrap();assert!(publish(&f,&p,&dst).is_err());assert_eq!(fs::read(&dst).unwrap(),b"preserve existing");assert!(p.exists());fs::remove_dir_all(d).unwrap();}
 #[test]fn replaced_partial_refused(){let(dst,d)=paths("replace");let p=partial_path(&dst);let f=OpenOptions::new().read(true).write(true).create_new(true).open(&p).unwrap();fs::rename(&p,d.join("held")).unwrap();fs::write(&p,b"replacement").unwrap();assert!(publish(&f,&p,&dst).is_err());assert!(!dst.exists());assert_eq!(fs::read(&p).unwrap(),b"replacement");fs::remove_dir_all(d).unwrap();}
}
