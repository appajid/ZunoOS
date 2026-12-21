//! Fixed portable application lifecycle. Never accepts executables or host paths.
use std::{fs,io::Write,os::{fd::AsRawFd,unix::{fs::{MetadataExt,OpenOptionsExt,symlink},process::ExitStatusExt}},path::{Path,Component},process::{Command,Stdio}};
const STATE:&str="/var/lib/zuno-notepad";
const PREFIX:&str="/var/lib/zuno-notepad/prefix";
const WORK:&str="/var/lib/zuno-notepad/work";
const BUNDLE:&str="/usr/share/zunoos/compat/notepad";
const UID:u32=985;
#[cfg(target_arch="aarch64")] const NOFOLLOW:i32=0x8000;
#[cfg(target_arch="x86_64")] const NOFOLLOW:i32=0x20000;
unsafe extern "C" {fn getuid()->u32;fn flock(fd:i32,op:i32)->i32;}
fn relative(s:&str)->bool{!s.is_empty()&&s.len()<=256&&s.is_ascii()&&!s.bytes().any(|c|c<32||c==127||c==b'\\')&&Path::new(s).components().all(|c|matches!(c,Component::Normal(_)))&&!s.split('/').any(|s|s.is_empty()||s=="."||s=="..")}
fn manifest(text:&str)->Result<Vec<(String,String)>,String>{
 if text.len()>65536{return Err("manifest too large".into());}
 let mut rows=Vec::new();
 for line in text.lines(){let(h,n)=line.split_once('\t').ok_or("invalid manifest")?;if h.len()!=64||!h.bytes().all(|c|c.is_ascii_hexdigit())||!relative(n)||rows.iter().any(|(_,old)|old==n){return Err("invalid manifest entry".into());}rows.push((h.to_owned(),n.to_owned()));}
 if rows.is_empty()||rows.len()>64||!rows.iter().any(|(_,n)|n=="notepad++.exe"){return Err("incomplete manifest".into());}Ok(rows)
}
fn digest(path:&Path)->Result<String,String>{
 let m=fs::symlink_metadata(path).map_err(|_|"payload absent")?;if !m.is_file()||m.len()>20*1024*1024{return Err("payload type/size rejected".into());}
 let o=Command::new("/usr/bin/timeout").args(["--kill-after=5s","10","/usr/bin/sha256sum"]).arg(path).stdin(Stdio::null()).output().map_err(|_|"hash unavailable")?;
 if !o.status.success(){return Err("hash failed".into());}let h=String::from_utf8(o.stdout).map_err(|_|"hash encoding")?;Ok(h.get(..64).ok_or("hash invalid")?.to_owned())
}
fn pe_machine(data:&[u8])->Option<u16>{if data.get(..2)!=Some(b"MZ"){return None;}let off=u32::from_le_bytes(data.get(0x3c..0x40)?.try_into().ok()?) as usize;if data.get(off..off.checked_add(4)?)!=Some(b"PE\0\0"){return None;}Some(u16::from_le_bytes(data.get(off+4..off+6)?.try_into().ok()?))}
fn verify(root:&Path,rows:&[(String,String)])->Result<(),String>{
 for(h,n)in rows{if digest(&root.join(n))?!=*h{return Err(format!("payload mismatch: {n}"));}}
 let d=fs::read(root.join("notepad++.exe")).map_err(|_|"PE unavailable")?;
 let expected=if cfg!(target_arch="aarch64"){0xaa64}else{0x8664};if pe_machine(&d)!=Some(expected){return Err("PE architecture mismatch".into());}Ok(())
}
fn environment(c:&mut Command){c.env_clear().env("PATH","/usr/bin:/bin").env("HOME",STATE).env("USER","zuno-notepad").env("WINEPREFIX",PREFIX).env("WINEARCH","win64").env("WAYLAND_DISPLAY",if Path::new("/run/zuno-notepad/wayland-0").exists(){"/run/zuno-notepad/wayland-0"}else{"/run/zuno/wayland-0"}).env("XDG_RUNTIME_DIR","/run/zuno-notepad").env("XDG_CACHE_HOME","/var/cache/zuno-notepad").env("WINEDLLOVERRIDES","mscoree,mshtml,winemenubuilder.exe=d").env("WINEDEBUG","-all").current_dir(WORK).stdin(Stdio::null());}
fn run(path:&str,args:&[&str],seconds:u32)->Result<(),String>{let mut c=if seconds==0{Command::new(path)}else{let mut c=Command::new("/usr/bin/timeout");c.arg("--kill-after=5s").arg(seconds.to_string()).arg(path);c};c.args(args);environment(&mut c);let s=c.status().map_err(|_|"runtime unavailable")?;if s.success(){Ok(())}else{Err(format!("runtime failed: code={:?} signal={:?}",s.code(),s.signal()))}}
fn server(arg:&str)->Result<(),String>{run("/usr/lib/wine/wineserver64",&[arg],30)}
fn no_z()->Result<(),String>{let p=Path::new(PREFIX).join("dosdevices/z:");match fs::symlink_metadata(&p){Ok(m)if m.file_type().is_symlink()=>fs::remove_file(p).map_err(|_|"drive removal".into()),Ok(_)=>Err("unexpected Z drive type".into()),Err(e)if e.kind()==std::io::ErrorKind::NotFound=>Ok(()),Err(_)=>Err("drive check".into())}}
fn task(s:&str)->bool{matches!(s,"prepare"|"launch"|"reopen"|"remove"|"status")}
fn apply(action:&str)->Result<(),String>{
 if !task(action){return Err("request rejected".into());}
 if unsafe{getuid()}!=UID{return Err("dedicated application identity required".into());}
 let state=fs::symlink_metadata(STATE).map_err(|_|"state unavailable")?;if !state.is_dir()||state.uid()!=UID||state.mode()&0o077!=0{return Err("private state rejected".into());}
 let lock=fs::OpenOptions::new().read(true).write(true).create(true).mode(0o600).custom_flags(NOFOLLOW).open(Path::new(STATE).join(".lock")).map_err(|_|"lock unavailable")?;
 if !lock.metadata().is_ok_and(|m|m.is_file()&&m.uid()==UID&&m.mode()&0o077==0)||unsafe{flock(lock.as_raw_fd(),6)}!=0{return Err("operation already running".into());}
 fs::create_dir_all(WORK).map_err(|_|"workspace unavailable")?;
 let prefix=Path::new(PREFIX);if fs::symlink_metadata(prefix).is_ok_and(|m|!m.is_dir()||m.file_type().is_symlink()){return Err("prefix type rejected".into());}
 if action=="remove"{if prefix.exists(){server("-w")?;fs::remove_dir_all(prefix).map_err(|_|"remove failed")?;}println!("M11_PROFILE_REMOVED workspace=preserved");return Ok(());}
 if action=="status"{println!("M11_STATUS prepared={}",prefix.join(".zuno-ready").is_file());return Ok(());}
 let rows=manifest(&fs::read_to_string(Path::new(BUNDLE).join("manifest.tsv")).map_err(|_|"bundle unavailable")?)?;verify(Path::new(BUNDLE),&rows)?;
 if action=="prepare"{
  if prefix.exists(){if !prefix.join(".zuno-ready").is_file(){return Err("partial prefix; remove explicitly before preparing".into());}verify(&prefix.join("drive_c/notepad"),&rows)?;println!("M11_PREPARED idempotent=1");return Ok(());}
  // Debian ships the native MinGW dependency outside Wine's builtin DLL set.
  #[cfg(target_arch="x86_64")]
  {
   let system32 = prefix.join("drive_c/windows/system32");
   fs::create_dir_all(&system32).map_err(|_| "cannot prepare system32")?;
   fs::copy("/usr/x86_64-w64-mingw32/lib/zlib1.dll", system32.join("zlib1.dll"))
       .map_err(|_| "cannot provision the x86-64 Wine zlib dependency")?;
  }
  println!("M11_PREFIX_BEGIN");run("/usr/lib/wine/wine64",&["wineboot.exe","--init"],180)?;server("-k")?;server("-w")?;no_z()?;
  let dest=prefix.join("drive_c/notepad");fs::create_dir(&dest).map_err(|_|"deployment failed")?;
  for(_,n)in &rows{let f=dest.join(n);fs::create_dir_all(f.parent().unwrap()).map_err(|_|"deployment directory failed")?;fs::copy(Path::new(BUNDLE).join(n),&f).map_err(|_|"deployment copy failed")?;fs::File::open(&f).and_then(|f|f.sync_all()).map_err(|_|"deployment sync failed")?;}
  verify(&dest,&rows)?;symlink(WORK,prefix.join("dosdevices/d:")).map_err(|_|"workspace drive failed")?;
  if !Path::new(WORK).join("seed.txt").exists(){let mut f=fs::OpenOptions::new().create_new(true).write(true).mode(0o600).custom_flags(NOFOLLOW).open(Path::new(WORK).join("seed.txt")).map_err(|_|"seed unavailable")?;f.write_all("ZunoOS M11 Windows editor test\ncafé\n".as_bytes()).and_then(|_|f.sync_all()).map_err(|_|"seed write failed")?;}
  fs::write(prefix.join(".zuno-ready"),b"notepad++ 8.9.9.1\n").map_err(|_|"ready write failed")?;fs::File::open(prefix).and_then(|f|f.sync_all()).map_err(|_|"prefix sync failed")?;println!("M11_PREPARED idempotent=0");return Ok(());
 }
 if !prefix.join(".zuno-ready").is_file(){return Err("prepare the portable app first".into());}verify(&prefix.join("drive_c/notepad"),&rows)?;no_z()?;
 let doc=if action=="reopen"{"D:\\saved-note.txt"}else{"D:\\seed.txt"};if action=="reopen"&&!Path::new(WORK).join("saved-note.txt").is_file(){return Err("saved document absent".into());}
 println!("M11_GUI_LAUNCH action={action}");run("/usr/lib/wine/wine64",&["C:\\notepad\\notepad++.exe","-multiInst","-noPlugin","-nosession",doc],0)?;server("-w")?;println!("M11_GUI_EXIT action={action}");Ok(())
}
fn main(){let a=std::env::args().collect::<Vec<_>>();let r=if a.len()==2{apply(&a[1])}else{Err("usage: zuno-compat prepare|launch|reopen|remove|status".into())};if let Err(e)=r{eprintln!("M11_COMPAT_ERROR {e}");std::process::exit(1);}}
#[cfg(test)]mod tests{use super::*;
 #[test]fn requests(){for a in ["prepare","launch","reopen","remove","status"]{assert!(task(a));}for a in ["","sh","launch /tmp/x","../remove","LAUNCH","launch\nremove"]{assert!(!task(a));}}
 #[test]fn paths(){for s in ["notepad++.exe","themes/DarkModeDefault.xml"]{assert!(relative(s));}for s in ["",".","..","../x","/tmp/x","a/../x","a//b","a/./b","a/","a\\b","a\nb","é"]{assert!(!relative(s));}}
 #[test]fn manifests(){let h="0".repeat(64);assert!(manifest(&format!("{h}\tnotepad++.exe\n")).is_ok());for s in ["".to_owned(),format!("x\tnotepad++.exe\n"),format!("{h}\t../notepad++.exe\n"),format!("{h}\tnotepad++.exe\n{h}\tnotepad++.exe\n"),format!("{h}\tother.exe\n")]{assert!(manifest(&s).is_err());}}
 #[test]fn pe_headers(){let mut d=vec![0;128];assert_eq!(pe_machine(&d),None);d[..2].copy_from_slice(b"MZ");d[0x3c..0x40].copy_from_slice(&64u32.to_le_bytes());d[64..68].copy_from_slice(b"PE\0\0");d[68..70].copy_from_slice(&0xaa64u16.to_le_bytes());assert_eq!(pe_machine(&d),Some(0xaa64));d[0x3c..0x40].copy_from_slice(&u32::MAX.to_le_bytes());assert_eq!(pe_machine(&d),None);}
 #[test]fn nofollow_abi(){let d=std::env::temp_dir().join(format!("zuno-compat-test-{}",std::process::id()));fs::create_dir(&d).unwrap();let f=d.join("data");fs::write(&f,b"safe").unwrap();symlink(&f,d.join("link")).unwrap();assert!(fs::OpenOptions::new().read(true).custom_flags(NOFOLLOW).open(d.join("link")).is_err());assert!(fs::OpenOptions::new().read(true).custom_flags(NOFOLLOW).open(&f).is_ok());fs::remove_dir_all(d).unwrap();}
}
