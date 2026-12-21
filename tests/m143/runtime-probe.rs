use std::{fs,os::unix::{fs::{MetadataExt,PermissionsExt},net::UnixStream},path::Path};
fn main(){
 let a=std::env::args().collect::<Vec<_>>();assert_eq!(a.len(),3);
 let p=Path::new(&a[2]);
 match a[1].as_str(){
 "private"=>{let m=fs::metadata(p).unwrap();assert!(m.is_dir());assert_eq!(m.permissions().mode()&0o777,0o700);println!("M143_PRIVATE uid={} gid={} mode=700",m.uid(),m.gid());},
 "connect"=>{let _s=UnixStream::connect(p).unwrap();println!("M143_CONNECT_ALLOWED");},
 "deny-connect"=>{let e=UnixStream::connect(p).unwrap_err();assert_eq!(e.kind(),std::io::ErrorKind::PermissionDenied);println!("M143_CONNECT_DENIED");},
 "deny-read"=>{let e=fs::read_dir(p).unwrap_err();assert_eq!(e.kind(),std::io::ErrorKind::PermissionDenied);println!("M143_DIRECTORY_DENIED");},
 _=>panic!("invalid QA operation")
 }
}
