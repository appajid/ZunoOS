//! Root-owned generation plus live kernel lease; peer checks remain mandatory.
use std::{fs,io::Read,os::{fd::AsRawFd,unix::fs::{MetadataExt,OpenOptionsExt}}};
#[cfg(target_arch="aarch64")] const NO_FOLLOW:i32=0x8000;
#[cfg(not(target_arch="aarch64"))] const NO_FOLLOW:i32=0x20000;
unsafe extern "C"{fn flock(fd:i32,operation:i32)->i32;}
pub fn generation()->Option<String> {
 let lock=fs::OpenOptions::new().read(true).custom_flags(NO_FOLLOW).open("/run/zuno-login/owner.lock").ok()?;
 let m=lock.metadata().ok()?;
 if !m.is_file()||m.uid()!=0||m.nlink()!=1||m.mode()&0o077!=0{return None;}
 if (unsafe{flock(lock.as_raw_fd(),1|4)})==0||std::io::Error::last_os_error().kind()!=std::io::ErrorKind::WouldBlock{return None;}
 let file=fs::OpenOptions::new().read(true).custom_flags(NO_FOLLOW).open("/run/zuno-login/active").ok()?;
 let m=file.metadata().ok()?;if !m.is_file()||m.uid()!=0||m.nlink()!=1||m.mode()&0o022!=0||m.len()!=37{return None;}
 let mut s=String::new();file.take(38).read_to_string(&mut s).ok()?;
 if !s.ends_with('\n')||s.len()!=37{return None;}s.pop();Some(s)
}
pub fn request(wire:&str)->Option<&str>{let (epoch,body)=wire.split_once('\t')?;if generation()?.as_str()!=epoch{return None;}Some(body)}
