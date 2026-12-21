#![no_std]
#![no_main]
use core::ffi::{c_char,c_int,c_void,CStr};
unsafe extern "C" {
 fn puts(s:*const c_char)->c_int;
 fn strcmp(a:*const c_char,b:*const c_char)->c_int;
 fn opendir(p:*const c_char)->*mut c_void;
 fn closedir(p:*mut c_void)->c_int;
 fn socket(domain:c_int,kind:c_int,protocol:c_int)->c_int;
 fn connect(fd:c_int,addr:*const c_void,len:u32)->c_int;
 fn close(fd:c_int)->c_int;
 fn __errno_location()->*mut c_int;
 fn abort()->!;
}
#[panic_handler] fn panic(_: &core::panic::PanicInfo)->!{unsafe{abort()}}
#[repr(C)] struct UnixAddress{family:u16,path:[u8;108]}
#[unsafe(no_mangle)] pub unsafe extern "C" fn main(argc:c_int,argv:*const *const c_char)->c_int{ unsafe {
 if argc!=3{return 64}let op=*argv.add(1);let path=*argv.add(2);
 if strcmp(op,c"deny-read".as_ptr())==0{
  let d=opendir(path);if !d.is_null(){closedir(d);return 1}
  if *__errno_location()!=13{return 2}puts(c"M143_DIRECTORY_DENIED".as_ptr());return 0
 }
 let deny=strcmp(op,c"deny-connect".as_ptr())==0;
 if !deny && strcmp(op,c"connect".as_ptr())!=0{return 64}
 let bytes=CStr::from_ptr(path).to_bytes();if bytes.len()>=108{return 64}
 let mut address=UnixAddress{family:1,path:[0;108]};
 for (i,b) in bytes.iter().enumerate(){address.path[i]=*b;}
 let fd=socket(1,1,0);if fd<0{return 3}
 let result=connect(fd,&address as *const _ as *const c_void,(2+bytes.len()+1) as u32);
 let err=*__errno_location();close(fd);
 if deny{if result!=-1||err!=13{return 4}puts(c"M143_CONNECT_DENIED".as_ptr());}
 else{if result!=0{return 5}puts(c"M143_CONNECT_ALLOWED".as_ptr());}0
}}
