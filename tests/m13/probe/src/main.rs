//! Fixed-purpose test probe. Never included in the production SquashFS.
use std::{fs,io::{Read,Write},os::unix::net::UnixStream,time::{Duration,Instant}};
fn bounded(s:&str,max:usize)->usize {let n=s.parse::<usize>().expect("integer");assert!((1..=max).contains(&n));n}
fn sample(){
 println!("M13_SAMPLE_BEGIN uptime={}",fs::read_to_string("/proc/uptime").unwrap().trim());
 for line in fs::read_to_string("/proc/meminfo").unwrap().lines(){if ["MemTotal:","MemAvailable:","SwapTotal:"].iter().any(|x|line.starts_with(x)){println!("M13_MEM {line}");}}
 println!("M13_CPU {}",fs::read_to_string("/proc/stat").unwrap().lines().next().unwrap());
 for entry in fs::read_dir("/proc").unwrap().flatten(){let p=entry.path();let name=fs::read_to_string(p.join("comm")).unwrap_or_default();if !["zuno-shell","weston"].contains(&name.trim()){continue;}
  let status=fs::read_to_string(p.join("status")).unwrap_or_default();let rss=status.lines().find(|x|x.starts_with("VmRSS:")).unwrap_or("VmRSS: 0 kB");let fds=fs::read_dir(p.join("fd")).map(|x|x.count()).unwrap_or(0);println!("M13_PROC name={} pid={} fds={} {}",name.trim(),entry.file_name().to_string_lossy(),fds,rss);
 }println!("M13_SAMPLE_END");
}
fn main(){let a=std::env::args().skip(1).collect::<Vec<_>>();match a.as_slice(){
 [mode] if mode=="sample"=>sample(),
 [mode,n] if mode=="pressure"=>{let mib=bounded(n,700);let mut data=vec![0u8;mib*1024*1024];for (i,p) in data.chunks_mut(4096).enumerate(){unsafe{std::ptr::write_volatile(p.as_mut_ptr(),(i%251+1) as u8);}}println!("M13_PRESSURE_READY bytes={} pid={}",data.len(),std::process::id());std::io::stdout().flush().unwrap();std::thread::sleep(Duration::from_secs(120));std::hint::black_box(data);},
 [mode,kind,n] if mode=="ipc"=>{assert!(["status","reject"].contains(&kind.as_str()));let count=bounded(n,128);let start=Instant::now();for _ in 0..count{let mut s=UnixStream::connect("/run/zuno-controls/socket").unwrap();s.set_read_timeout(Some(Duration::from_secs(75))).unwrap();s.set_write_timeout(Some(Duration::from_secs(3))).unwrap();s.write_all(if kind=="status"{b"STATUS\n"}else{b"M13_INVALID\n"}).unwrap();let mut out=String::new();s.take(8192).read_to_string(&mut out).unwrap();assert!(out.starts_with(if kind=="status"{"OK\n"}else{"ERR\n"}),"unexpected IPC response");}println!("M13_IPC_VERIFIED kind={kind} count={count} elapsed_ms={}",start.elapsed().as_millis());},
 _=>panic!("fixed probe modes: sample | pressure 1..700 | ipc status/reject 1..128")}}
#[cfg(test)] mod tests{use super::*;#[test]fn allocation_bounds(){assert_eq!(bounded("600",700),600);assert!(std::panic::catch_unwind(||bounded("0",700)).is_err());assert!(std::panic::catch_unwind(||bounded("701",700)).is_err());}#[test]fn request_bounds(){assert_eq!(bounded("100",128),100);assert!(std::panic::catch_unwind(||bounded("129",128)).is_err());}}
