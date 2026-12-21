//! Fixed-path, bounded read-only system snapshot. No process execution.
use std::{fs,io::Read,os::unix::fs::{OpenOptionsExt,MetadataExt}};
use super::NO_FOLLOW;
fn read(path:&str,limit:usize)->Result<String,String>{
 let f=fs::OpenOptions::new().read(true).custom_flags(NO_FOLLOW).open(path).map_err(|_|"System details unavailable")?;
 let mut b=Vec::new();f.take((limit+1) as u64).read_to_end(&mut b).map_err(|_|"System details unavailable")?;
 if b.len()>limit{return Err("System details unavailable".into());}
 String::from_utf8(b).map_err(|_|"System details unavailable".into())
}
fn token(s:&str,max:usize)->bool{!s.is_empty()&&s.len()<=max&&s.bytes().all(|c|c.is_ascii_alphanumeric()||b"._+-".contains(&c))}
fn memory(s:&str)->Option<(u64,u64)>{
 let(mut total,mut available)=(None,None);
 for l in s.lines(){let mut p=l.split_whitespace();let key=p.next()?;let out=match key{"MemTotal:"=>&mut total,"MemAvailable:"=>&mut available,_=>continue};
  let n=p.next()?.parse::<u64>().ok()?;if p.next()!=Some("kB")||p.next().is_some()||out.replace(n).is_some(){return None;}
 }
 let(t,a)=(total?,available?);if t==0||t>(1u64<<50)||a>t{None}else{Some((t,a))}
}
fn slot(s:&str)->Option<&str>{let mut v=None;for p in s.split_whitespace(){if let Some(n)=p.strip_prefix("rauc.slot="){if !["A","B"].contains(&n)||v.replace(n).is_some(){return None;}}}v}
fn receipt(s:&str)->Option<(&str,&str)>{let p=s.split_whitespace().collect::<Vec<_>>();if p.len()!=3||p[0].len()!=32||!p[0].bytes().all(|c|c.is_ascii_hexdigit()&&!c.is_ascii_uppercase())||!["A","B"].contains(&p[1])||!["pending","ready","failed"].contains(&p[2]){None}else{Some((p[2],p[1]))}}
fn last_request()->(&'static str,String){
 let path="/state/rauc/update-receipt";
 let m=match fs::symlink_metadata(path){Ok(m)=>m,Err(e) if e.kind()==std::io::ErrorKind::NotFound=>return ("none","-".into()),Err(_)=>return ("unavailable","-".into())};
 if !m.is_file()||m.uid()!=0||m.mode()&0o777!=0o600||m.len()>128{return ("unavailable","-".into());}
 match read(path,128).ok().and_then(|s|receipt(&s).map(|(state,source)|(state.to_owned(),source.to_owned()))){
  Some((s,source))=>match s.as_str(){"pending"=>("pending",source),"ready"=>("ready",source),"failed"=>("failed",source),_=>("unavailable","-".into())},None=>("unavailable","-".into())
 }
}
pub fn snapshot()->Result<String,String>{
 let k=read("/proc/sys/kernel/osrelease",97)?;let k=k.trim_end_matches('\n');
 let v=read("/usr/lib/zunoos/system-version",33)?;let v=v.trim_end_matches('\n');
 if !token(k,96)||!token(v,32){return Err("System details unavailable".into());}
 let m=read("/proc/meminfo",65536)?;let(t,a)=memory(&m).ok_or("System memory unavailable")?;
 let c=read("/proc/cmdline",8192)?;let s=slot(&c).ok_or("Boot slot unavailable")?;
 let(u,source)=last_request();let arch=std::env::consts::ARCH;
 if !["aarch64","x86_64"].contains(&arch){return Err("Architecture unavailable".into());}
 let out=format!("ZUNO_SYSTEM_V1\nbuild=M14.10\narch={arch}\nkernel={k}\nversion={v}\nslot={s}\ntotal_kib={t}\navailable_kib={a}\nupdate={u}\nupdate_source={source}\n");
 if out.len()>1024{return Err("System details unavailable".into());}Ok(out)
}
#[cfg(test)]mod tests{use super::*;
 #[test]fn memory_boundaries(){assert_eq!(memory("MemTotal: 100 kB\nMemAvailable: 60 kB\n"),Some((100,60)));for s in ["MemTotal: 0 kB\nMemAvailable: 0 kB","MemTotal: 1 kB\nMemAvailable: 2 kB","MemTotal: 1 kB\nMemTotal: 1 kB\nMemAvailable: 0 kB","MemTotal: 1 MB\nMemAvailable: 0 kB","MemTotal: 1 kB extra\nMemAvailable: 0 kB","MemTotal: 1 kB"]{assert_eq!(memory(s),None,"{}",s);}}
 #[test]fn slot_and_receipt(){assert_eq!(slot("quiet rauc.slot=B zuno.m12=1"),Some("B"));for s in ["","rauc.slot=C","rauc.slot=A rauc.slot=A"]{assert_eq!(slot(s),None);}let id="0123456789abcdef0123456789abcdef";for state in ["pending","ready","failed"]{assert_eq!(receipt(&format!("{id} A {state}\n")),Some((state,"A")));}for s in ["x A ready","0123456789abcdef0123456789abcdef B ready extra","0123456789abcdef0123456789abcdef C ready","0123456789abcdef0123456789abcdef A complete"]{assert_eq!(receipt(s),None);}}
 #[test]fn tokens(){for s in ["","line\nbreak","a/b","a b"]{assert!(!token(s,96));}assert!(token("7.3.4-zuno-m12",96));}
}
