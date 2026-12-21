//! Offline copy-only LUKS2 header recovery. Local operator pin, not release signing.
use std::{env,fs::{self,File,OpenOptions},io::{Read,Write,Seek,SeekFrom},os::{fd::{AsRawFd,FromRawFd},unix::fs::{MetadataExt,OpenOptionsExt}},path::{Path,PathBuf},process::{Command,Stdio},collections::BTreeMap};
unsafe extern "C" {fn geteuid()->u32;fn memfd_create(n:*const i8,flags:u32)->i32;fn fcntl(fd:i32,cmd:i32,arg:i32)->i32;fn flock(fd:i32,op:i32)->i32;fn linkat(a:i32,b:*const std::ffi::c_char,c:i32,d:*const std::ffi::c_char,e:i32)->i32;}
type R<T>=Result<T,String>;
fn need(v:bool,s:&str)->R<()>{if v{Ok(())}else{Err(s.into())}}
fn run(p:&str,a:&[&str])->R<String>{let r=Command::new(p).args(a).env_clear().env("PATH","/usr/sbin:/usr/bin:/sbin:/bin").env("LC_ALL","C").output().map_err(|_|format!("execute {p}"))?;need(r.status.success(),&format!("{p} refused"))?;Ok(String::from_utf8_lossy(&r.stdout).trim().into())}
fn hash(p:&str)->R<String>{Ok(run("/usr/bin/sha256sum",&[p])?.split_whitespace().next().ok_or("digest missing")?.into())}
fn fdpath(f:&File)->String{format!("/proc/{}/fd/{}",std::process::id(),f.as_raw_fd())}
fn regular(p:&Path)->R<File>{let m=fs::symlink_metadata(p).map_err(|_|"input missing")?;need(m.is_file()&&m.nlink()==1,"single regular input required")?;let f=OpenOptions::new().read(true).custom_flags(0x20000).open(p).map_err(|_|"input open")?;let h=f.metadata().map_err(|_|"input stat")?;need(h.dev()==m.dev()&&h.ino()==m.ino(),"input changed")?;need(unsafe{flock(f.as_raw_fd(),1|4)}==0,"input busy")?;Ok(f)}
fn sealed_header(p:&Path)->R<File>{let mut source=regular(p)?;let size=source.metadata().map_err(|_|"header stat")?.len();need((16384..=32*1024*1024).contains(&size),"header cap")?;let fd=unsafe{memfd_create(b"zuno-recovery-header\0".as_ptr().cast(),3)};need(fd>=0,"header snapshot")?;let mut held=unsafe{File::from_raw_fd(fd)};let count=std::io::copy(&mut (&mut source).take(32*1024*1024+1),&mut held).map_err(|_|"header snapshot copy")?;need(count==size&&unsafe{fcntl(fd,1033,15)}==0,"header snapshot seal")?;held.seek(SeekFrom::Start(0)).map_err(|_|"header snapshot seek")?;Ok(held)}
fn native()->&'static str{if cfg!(target_arch="aarch64"){"arm64"}else{"amd64"}}
fn crc(b:&[u8])->u32{let mut c=!0u32;for x in b{c^=*x as u32;for _ in 0..8{c=(c>>1)^if c&1!=0{0xedb88320}else{0};}}!c}
fn u32at(b:&[u8],n:usize)->u32{u32::from_le_bytes(b[n..n+4].try_into().unwrap())}
fn u64at(b:&[u8],n:usize)->u64{u64::from_le_bytes(b[n..n+8].try_into().unwrap())}
fn hex(b:&[u8])->String{b.iter().map(|n|format!("{n:02x}")).collect()}
fn at(f:&mut File,n:u64,size:usize)->R<Vec<u8>>{let mut b=vec![0;size];f.seek(SeekFrom::Start(n)).map_err(|_|"seek")?;f.read_exact(&mut b).map_err(|_|"read")?;Ok(b)}
fn geometry(f:&mut File)->R<BTreeMap<String,String>>{
 let size=f.metadata().map_err(|_|"stat")?.len();let desktop = size == (2756+6144)*1024*1024;
 need(size==2756*1024*1024 || desktop,"unsupported image size")?;
 let h=at(f,512,512)?;need(&h[..8]==b"EFI PART"&&u32at(&h,12)==92&&u32at(&h,80)==128&&u32at(&h,84)==128&&u64at(&h,72)==2,"GPT geometry")?;
 let mut ch=h[..92].to_vec();ch[16..20].fill(0);need(crc(&ch)==u32at(&h,16),"GPT checksum")?;let t=at(f,1024,16384)?;need(crc(&t)==u32at(&h,88),"GPT entries checksum")?;
 let b=at(f,size-512,512)?;let mut cb=b[..92].to_vec();cb[16..20].fill(0);need(&b[..8]==b"EFI PART"&&crc(&cb)==u32at(&b,16)&&b[56..72]==h[56..72]&&u64at(&b,32)==1&&u64at(&h,32)==size/512-1,"backup GPT")?;need(u64at(&h,24)==1 && u64at(&b,24)==size/512-1 && u64at(&b,72)==size/512-33
     && b[40..56]==h[40..56] && b[80..92]==h[80..92],"backup GPT geometry")?;
 need(at(f,u64at(&b,72)*512,16384)?==t,"backup GPT table")?;
 let e=&t[5*128..6*128];let start=u64at(e,32);let end=u64at(e,40);need(start>0&&end>=start&&end<size/512-33,"state bounds")?;
 if desktop {
     let label: Vec<u8> = "ZUNOSTATE".encode_utf16().flat_map(u16::to_le_bytes).collect();
     need(start==4591616 && end-start+1==6656*2048 && e[56..56+label.len()]==label
         && t[6*128..].iter().all(|byte| *byte==0),"unsupported desktop state geometry")?;
     need(u64at(&h,40)==34 && u64at(&h,48)==size/512-34,"desktop usable sectors")?;
     let mut previous_end=33;
     for part in t[..6*128].chunks_exact(128) {
         let first=u64at(part,32);
         let last=u64at(part,40);
         need(part[..16].iter().any(|b|*b!=0) && first>previous_end && last>=first && last<=u64at(&h,48),"overlapping or invalid desktop partition")?;
         previous_end=last;
     }
 }
 let marker=at(f,524288,64)?;need(marker.starts_with(format!("ZUNO_INSTALL_M12 arch={}\n",native()).as_bytes()),"image architecture")?;
 let mut m:BTreeMap<String,String>=BTreeMap::new();m.insert("format".into(),"ZUNO_RECOVERY_BINDING_V1".into());m.insert("arch".into(),native().into());m.insert("image_bytes".into(),size.to_string());m.insert("disk_guid".into(),hex(&h[56..72]));m.insert("state_guid".into(),hex(&e[16..32]));m.insert("state_offset".into(),(start*512).to_string());m.insert("state_bytes".into(),((end-start+1)*512).to_string());Ok(m)
}
struct Loop{dev:String}impl Drop for Loop{fn drop(&mut self){let _=Command::new("/usr/sbin/losetup").args(["-d",&self.dev]).status();}}
fn loopdev(f:&File,ro:bool)->R<Loop>{let mut a=vec!["--find","--show","--partscan"];if ro{a.push("--read-only");}let p=fdpath(f);a.push(&p);Ok(Loop{dev:run("/usr/sbin/losetup",&a)?})}
fn newpath(p:&Path)->R<()>{need(p.is_absolute()&&p.parent().is_some(),"absolute output required")?;let parent=p.parent().unwrap();need(fs::canonicalize(parent).map_err(|_|"parent missing")?==parent,"canonical parent required")?;need(p.file_name().is_some()&&!p.components().any(|x|matches!(x,std::path::Component::ParentDir|std::path::Component::CurDir)),"canonical output required")?;need(fs::symlink_metadata(p).is_err(),"existing output refused")?;need(run("/usr/bin/findmnt",&["-n","-o","FSTYPE","-T",parent.to_str().ok_or("path encoding")?])?=="ext4","unsupported destination filesystem; ext4 required")}
// The partition device created by --partscan can disappear during udev
// processing. For binding, map only the GPT-validated state extent. Never
// fall back to a whole-image UUID or retry a failed authentication operation.
fn binding_uuid(source:&File, geometry:&BTreeMap<String,String>)->R<String>{
    let offset=&geometry["state_offset"];
    let size=&geometry["state_bytes"];
    let dev=run("/usr/sbin/losetup",&["--find","--show","--read-only",
        "--offset",offset,"--sizelimit",size,&fdpath(source)])?;
    let state=Loop{dev};
    run("/usr/sbin/cryptsetup",&["luksUUID",&state.dev])
        .map_err(|_|"state UUID unavailable during binding".into())
}
fn bind(image:&Path,backup:&Path,output:&Path)->R<()>{newpath(output)?;let mut source=regular(image)?;let header=sealed_header(backup)?;let mut m=geometry(&mut source)?;let count=header.metadata().map_err(|_|"header metadata")?.len();need(count>=16384&&count<=32*1024*1024&&count<m["state_bytes"].parse().map_err(|_|"state bytes")?,"backup bounds")?;
 let id=binding_uuid(&source,&m)?;need(run("/usr/sbin/cryptsetup",&["luksUUID",&fdpath(&header)])?==id,"header UUID mismatch")?;need(run("/usr/sbin/cryptsetup",&["luksDump",&fdpath(&header)])?.lines().any(|l|l.split_whitespace().collect::<Vec<_>>()==["Version:","2"]),"LUKS2 backup required")?;
 m.insert("luks_uuid".into(),id);m.insert("backup_bytes".into(),count.to_string());m.insert("backup_sha256".into(),hash(&fdpath(&header))?);
 let text=m.iter().map(|(k,v)|format!("{k}={v}\n")).collect::<String>();let mut out=OpenOptions::new().write(true).create_new(true).mode(0o600).open(output).map_err(|_|"exclusive binding create")?;out.write_all(text.as_bytes()).map_err(|_|"binding write")?;out.sync_all().map_err(|_|"binding sync")?;File::open(output.parent().unwrap()).and_then(|f|f.sync_all()).map_err(|_|"binding directory sync")?;println!("ZUNO_RESCUE BINDING_CREATED sha256={}",hash(output.to_str().ok_or("path encoding")?)?);Ok(())}
fn manifest(p:&Path,pin:&str)->R<BTreeMap<String,String>>{let mut f=regular(p)?;need(f.metadata().map_err(|_|"binding stat")?.len()<=4096,"binding cap")?;need(hash(&fdpath(&f))?==pin,"binding digest refused")?;let mut s=String::new();f.read_to_string(&mut s).map_err(|_|"binding text")?;let mut m:BTreeMap<String,String>=BTreeMap::new();for line in s.lines(){let (k,v)=line.split_once('=').ok_or("binding syntax")?;need(!k.is_empty()&&!v.is_empty()&&m.insert(k.into(),v.into()).is_none(),"binding duplicate")?;}need(m.keys().map(|k|k.as_str()).collect::<Vec<_>>()==["arch","backup_bytes","backup_sha256","disk_guid","format","image_bytes","luks_uuid","state_bytes","state_guid","state_offset"]&&m.get("format").map(|s:&String|s.as_str())==Some("ZUNO_RECOVERY_BINDING_V1")&&m.get("arch").map(|s:&String|s.as_str())==Some(native()),"binding schema/architecture")?;Ok(m)}
fn region(f:&mut File,offset:u64,length:u64)->R<String>{let mut child=Command::new("/usr/bin/sha256sum").stdin(Stdio::piped()).stdout(Stdio::piped()).spawn().map_err(|_|"region hash")?;let mut sink=child.stdin.take().unwrap();f.seek(SeekFrom::Start(offset)).map_err(|_|"region seek")?;let mut buf=vec![0;1024*1024];let mut left=length;while left>0{let n=std::cmp::min(left,buf.len() as u64) as usize;f.read_exact(&mut buf[..n]).map_err(|_|"region read")?;sink.write_all(&buf[..n]).map_err(|_|"region feed")?;left-=n as u64;}drop(sink);let out=child.wait_with_output().map_err(|_|"region wait")?;need(out.status.success(),"region status")?;Ok(String::from_utf8_lossy(&out.stdout).split_whitespace().next().ok_or("region digest")?.into())}
fn restore(image:&Path,output:&Path,backup:&Path,binding:&Path,pin:&str)->R<()>{newpath(output)?;need(output.extension().is_some_and(|s|s=="img"),"new .img required")?;let mut partial=output.as_os_str().to_os_string();partial.push(".partial");let partial=PathBuf::from(partial);need(fs::symlink_metadata(&partial).is_err(),"existing partial refused")?;
 let m=manifest(binding,pin)?;let mut source=regular(image)?;let geometry=geometry(&mut source)?;for (k,v) in geometry{need(m.get(&k)==Some(&v),"image/binding identity mismatch")?;}let header=sealed_header(backup)?;need(header.metadata().map_err(|_|"header stat")?.len().to_string()==m["backup_bytes"]&&hash(&fdpath(&header))?==m["backup_sha256"],"backup digest/size refused")?;need(run("/usr/sbin/cryptsetup",&["luksUUID",&fdpath(&header)])?==m["luks_uuid"],"backup UUID refused")?;
 let size=source.metadata().map_err(|_|"image stat")?.len();let offset:u64=m["state_offset"].parse().map_err(|_|"offset")?;let count:u64=m["backup_bytes"].parse().map_err(|_|"count")?;need(count<=32*1024*1024&&count>=16384&&offset.checked_add(count).is_some_and(|e|e<size),"restore bounds")?;
 let available=run("/usr/bin/df",&["-B1","--output=avail",output.parent().unwrap().to_str().ok_or("output encoding")?])?;let free:u64=available.lines().last().ok_or("free space")?.trim().parse().map_err(|_|"free space parse")?;need(free>=size+32*1024*1024,"insufficient destination space")?;
 let digest=hash(&fdpath(&source))?;let original=source.metadata().map_err(|_|"source stat")?;let mut out=OpenOptions::new().read(true).write(true).create_new(true).mode(0o600).open(&partial).map_err(|_|"exclusive partial create")?;need(unsafe{flock(out.as_raw_fd(),2|4)}==0,"output busy")?;out.set_len(size).map_err(|_|"output length")?;source.seek(SeekFrom::Start(0)).map_err(|_|"copy seek")?;let mut buf=vec![0;1024*1024];loop{let n=source.read(&mut buf).map_err(|_|"copy read")?;if n==0{break;}if buf[..n].iter().all(|b|*b==0){out.seek(SeekFrom::Current(n as i64)).map_err(|_|"sparse seek")?;}else{out.write_all(&buf[..n]).map_err(|_|"copy write")?;}}out.sync_all().map_err(|_|"copy sync")?;need(hash(&fdpath(&out))?==digest,"copy readback mismatch; partial retained")?;let now=source.metadata().map_err(|_|"source final stat")?;need(original.len()==now.len()&&original.mtime()==now.mtime()&&original.mtime_nsec()==now.mtime_nsec()&&original.ctime()==now.ctime()&&original.ctime_nsec()==now.ctime_nsec(),"source changed; partial retained")?;
 let before_boot=region(&mut out,0,offset)?;let before_payload=region(&mut out,offset+count,size-offset-count)?;
 {let l=loopdev(&out,false)?;run("/usr/sbin/cryptsetup",&["luksHeaderRestore","--batch-mode","--header-backup-file",&fdpath(&header),&(l.dev.clone()+"p6")])?;need(run("/usr/sbin/cryptsetup",&["luksUUID",&(l.dev.clone()+"p6")])?==m["luks_uuid"],"restored UUID mismatch; partial retained")?;}
 out.sync_all().map_err(|_|"restored sync")?;need(region(&mut out,0,offset)?==before_boot&&region(&mut out,offset+count,size-offset-count)?==before_payload,"non-header contents changed; partial retained")?;
 let named=fs::symlink_metadata(&partial).map_err(|_|"partial missing")?;let held=out.metadata().map_err(|_|"held stat")?;need(named.dev()==held.dev()&&named.ino()==held.ino()&&named.nlink()==1,"partial identity changed")?;let dest=std::ffi::CString::new(output.as_os_str().as_encoded_bytes()).map_err(|_|"output encoding")?;File::open(output.parent().unwrap()).and_then(|f|f.sync_all()).map_err(|_|"prepublish sync")?;
 need(unsafe{linkat(out.as_raw_fd(),b"\0".as_ptr().cast(),-100,dest.as_ptr(),0x1000)}==0,"exclusive publication failed; partial retained")?;File::open(output.parent().unwrap()).and_then(|f|f.sync_all()).map_err(|_|"published directory sync; inspect final")?;fs::remove_file(partial).map_err(|_|"published partial cleanup; inspect final")?;File::open(output.parent().unwrap()).and_then(|f|f.sync_all()).map_err(|_|"cleanup directory sync; inspect final")?;
 println!("ZUNO_RESCUE RESTORED_NEW_COPY non_header_bytes_unchanged=1 source_unchanged=1");Ok(())}
fn main(){let a:Vec<String>=env::args().collect();let r=(||{need(unsafe{geteuid()}==0,"root required")?;match a.get(1).map(|s|s.as_str()){Some("bind") if a.len()==5=>bind(Path::new(&a[2]),Path::new(&a[3]),Path::new(&a[4])),Some("restore") if a.len()==8&&a[7]=="--restore-new-copy"=>restore(Path::new(&a[2]),Path::new(&a[3]),Path::new(&a[4]),Path::new(&a[5]),&a[6]),_=>Err("Usage: zuno-rescue bind IMAGE HEADER NEW.binding | restore DAMAGED NEW.img HEADER BINDING TRUSTED_SHA256 --restore-new-copy".into())}})();if let Err(e)=r{eprintln!("ZUNO_RESCUE REFUSED {e}");std::process::exit(2);}}
