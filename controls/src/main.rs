//! Socket-activated trusted desktop controls. No shell, arbitrary path or executable requests.
use std::{fs,io::{Read,Write},os::{fd::{AsRawFd,FromRawFd},unix::{net::{UnixListener,UnixStream},fs::{OpenOptionsExt,MetadataExt}}},process::{Command,Stdio},time::Duration};
#[cfg(target_arch="aarch64")] const NO_FOLLOW:i32=0x8000;
#[cfg(target_arch="x86_64")] const NO_FOLLOW:i32=0x20000;
mod system_info;
mod desktop_updates;
mod session_admission;
mod windows_runtime;
mod fex_editor;
fn has_runtime_pack(platform: &str, serial: &str) -> bool {
    use std::path::Path;
    Path::new(&format!("/usr/lib/zunoos/{platform}-pack.pin")).is_file()
        && (Path::new(&format!("/dev/disk/by-id/virtio-{serial}")).exists()
            || Path::new(&format!("/state/compat-media/{platform}.squashfs")).is_file())
}
fn editor_unit(task:&str)->Option<String>{if ["prepare","launch","remove"].contains(&task){Some(format!("zuno-notepad@{task}.service"))}else{None}}
#[repr(C)] struct Cred{pid:i32,uid:u32,gid:u32}
#[repr(C)] struct Poll{fd:i32,events:i16,revents:i16}
unsafe extern "C"{fn getsockopt(fd:i32,level:i32,opt:i32,v:*mut Cred,n:*mut u32)->i32;fn poll(p:*mut Poll,n:usize,ms:i32)->i32;fn flock(fd:i32,op:i32)->i32;}
fn command(path:&str,args:&[&str])->Result<String,String>{
 let o=Command::new("/usr/bin/timeout").args(["20",path]).args(args).stdin(Stdio::null()).output().map_err(|_|"Command unavailable")?;
 let text=String::from_utf8_lossy(&o.stdout).chars().filter(|c|!c.is_control()||*c=='\n'||*c=='\t').take(4096).collect::<String>();
 if o.status.success(){Ok(text)}else{Err("Operation failed; inspect diagnostics".into())}
}
fn iface(s:&str)->bool{!s.is_empty()&&s.len()<=32&&s.bytes().all(|c|c.is_ascii_alphanumeric()||b"_.:-".contains(&c))&&fs::metadata(format!("/sys/class/net/{s}")).is_ok()}
fn unhex(s:&str)->Result<String,String>{if !s.is_ascii()||s.len()>256||s.len()%2!=0{return Err("Invalid text".into());}let b=(0..s.len()).step_by(2).map(|i|u8::from_str_radix(&s[i..i+2],16).map_err(|_|"Invalid text".to_string())).collect::<Result<Vec<_>,_>>()?;let t=String::from_utf8(b).map_err(|_|"Invalid text")?;if t.chars().any(char::is_control){return Err("Invalid text".into());}Ok(t)}
fn write_private(name:&str,data:&[u8])->Result<(),String>{
 let path=format!("/run/zuno-controls/{name}");
 let mut f=fs::OpenOptions::new().create(true).truncate(true).write(true).mode(0o600).custom_flags(NO_FOLLOW).open(path).map_err(|_|"Configuration unavailable")?;
 f.write_all(data).map_err(|_|"Configuration unavailable".into())
}
fn wifi_lock()->Result<fs::File,String>{let f=fs::OpenOptions::new().create(true).read(true).write(true).mode(0o600).custom_flags(NO_FOLLOW).open("/run/zuno-controls/wifi.lock").map_err(|_|"Wi-Fi lock unavailable")?;let m=f.metadata().map_err(|_|"Wi-Fi lock unavailable")?;if !m.is_file()||m.uid()!=0||m.mode()&0o022!=0||unsafe{flock(f.as_raw_fd(),2)}!=0{return Err("Wi-Fi lock rejected".into());}Ok(f)}
fn wifi_intent(connected:bool,interface:&str)->Result<(),String>{let generation=fs::read_to_string("/proc/sys/kernel/random/uuid").map_err(|_|"Wi-Fi state unavailable")?;write_private("wifi.intent",format!("{}\n{}\n{}\n",if connected{"connected"}else{"disconnected"},interface,generation.trim()).as_bytes())}
fn zip_busy(task: &str) -> Result<bool,String> {
    let unit = format!("zuno-windows@{task}.service");
    unit_busy(&unit)
}
fn unit_busy(unit: &str) -> Result<bool,String> {
    // A job waiting for the verified Wine pack can still report ActiveState=inactive.
    let jobs = command("/usr/bin/systemctl",&["list-jobs","--no-legend","--plain",unit])?;
    if !jobs.trim().is_empty() {return Ok(true);}
    let state = command("/usr/bin/systemctl",&["show","--property=ActiveState","--value",unit])?;
    Ok(["activating","active","deactivating"].contains(&state.trim()))
}
fn windows_available(task: &str) -> bool {
    let file = |path: &str| std::path::Path::new(path).is_file();
    if cfg!(target_arch="aarch64") {
        // No direct install on ARM. The guided inbox is checked by the worker.
        return task != "install" && file("/run/zuno-fex/ready")
            && file("/run/fex/bin/FEX") && file("/run/fex/bin/FEXServer")
            && file("/run/fex/root/usr/lib/wine/wine64");
    }
    cfg!(target_arch="x86_64") &&
        (file("/usr/lib/wine/wine64") || has_runtime_pack("windows","zuno-winprofile"))
}
fn zip_installed() -> bool {
    let state = std::path::Path::new("/state/zuno-windows");
    if state.is_dir() {
        return state.join(".installed").is_file() && state.join("prefix/drive_c/7-Zip/7zFM.exe").is_file();
    }
    std::path::Path::new("/var/lib/zuno-windows/prefix/drive_c/7-Zip/7zFM.exe").is_file()
}
fn launch_failed(name:&str)->String{format!("{name} did not start. Remove it, install it again and retry.")}
fn apk_registered() -> bool { std::path::Path::new("/state/zuno-apk-registry/notepad").is_file() }
fn action(req:&str)->Result<String,String>{
 let a=req.split('\t').collect::<Vec<_>>();
 match a.as_slice(){
 ["WINRUNTIME","status"]=>windows_runtime::manage("status"),
 ["WINRUNTIME",task @ ("install"|"remove"),"CONFIRM"]=>windows_runtime::manage(task),
 ["UPDATEFILES"]=>desktop_updates::list(),
 ["UPDATE",name,"CONFIRM"]=>desktop_updates::stage(name),
 ["UPDATECHECK",name]=>desktop_updates::progress(name),
 ["SYSTEM"]=>system_info::snapshot(),
 ["STATUS"]=>{let mut s=String::new();s.push_str(if zip_installed(){"7-Zip installed\n"}else{"7-Zip not installed\n"});if fex_editor::installed(){s.push_str("FEX editor installed\n");}if apk_registered(){s.push_str("Android Notepad installed\n");}s.push_str(if std::path::Path::new("/state/zuno-notepad/prefix/.zuno-ready").is_file() || std::path::Path::new("/var/lib/zuno-notepad/prefix/.zuno-ready").is_file(){"Notepad++ runtime prepared\n"}else{"Notepad++ runtime not prepared\n"});for (title,path,args) in [("Network","/usr/sbin/ip",vec!["-brief","address"]),("Audio","/usr/bin/amixer",vec!["-M","-c","0","sget","Master"]),("Windows","/usr/bin/systemctl",vec!["is-active","zuno-windows@launch.service"]),("Android","/usr/bin/systemctl",vec!["show","--property=ActiveState","--value","zuno-android-settings.service"]) ]{s.push_str(title);s.push('\n');s.push_str(&command(path,&args).unwrap_or_else(|_|"Unavailable or inactive\n".into()));}Ok(s)},
 [app @ ("MOUSEPAD"|"NET"|"GNUMERIC"|"ABIWORD"|"DRAWING"|"GEANY"|"XARCHIVER"),task] if ["install","launch","remove"].contains(task)=>{
    let (name,pin,package,service) = if *app=="XARCHIVER" {
        ("Xarchiver","/usr/lib/zunoos/xarchiver.pin","zuno-xarchiver-package","zuno-xarchiver.service")
    } else if *app=="GEANY" {
        ("Geany","/usr/lib/zunoos/geany.pin","zuno-geany-package","zuno-geany.service")
    } else if *app=="DRAWING" {
        ("Drawing","/usr/lib/zunoos/drawing.pin","zuno-drawing-package","zuno-drawing.service")
    } else if *app=="ABIWORD" {
        ("AbiWord","/usr/lib/zunoos/abiword.pin","zuno-abiword-package","zuno-abiword.service")
    } else if *app=="GNUMERIC" {
        ("Gnumeric","/usr/lib/zunoos/gnumeric.pin","zuno-gnumeric-package","zuno-gnumeric.service")
    } else if *app=="NET" {
        ("Net","/usr/lib/zunoos/net.pin","zuno-net-package","zuno-net.service")
    } else {
        ("Mousepad","/usr/lib/zunoos/mousepad.pin","zuno-native-editor","zuno-mousepad.service")
    };
    if !std::path::Path::new(pin).is_file(){return Err(format!("{name} unavailable"));}
    if unit_busy(&format!("{package}@install.service"))? || unit_busy(&format!("{package}@remove.service"))? {
        return Err(format!("{name} package operation in progress"));
    }
    if *task=="remove" && unit_busy(service)? {return Err(format!("Close {name} before removing it"));}
    let unit=if *task=="launch"{service.into()}else{format!("{package}@{task}.service")};
    command("/usr/bin/systemctl",&["start",&unit])?;
    // systemd reports success when a start condition skips the unit, so check
    // that the editor is really running before telling the user it opened.
    if *task=="launch" && !unit_busy(&unit)? {return Err(launch_failed(name));}
    Ok(format!("{name} request completed"))
 },
 ["REMOVESTATE", app @ ("APK"|"WINDOWS"), task @ ("remove-keep"|"remove-delete")]=>{
    let prefix=if *app=="APK"{"zuno-apk"}else{"zuno-windows"};
    let unit=format!("{prefix}@{task}.service");
    if unit_busy(&unit)? {return Ok("Removing".into());}
    let installed=if *app=="APK"{apk_registered()}else{zip_installed()};
    let result=command("/usr/bin/systemctl",&["show","--property=Result","--value",&unit])?;
    if installed || result.trim()!="success"{return Err("Removal did not finish. Check Apps and retry.".into());}
    Ok("Removed".into())
 },
 ["APKSTATE"]=>Ok(if unit_busy("zuno-apk@install.service")?{"Installing"}else if apk_registered(){"Installed"}else{"Incomplete"}.into()),
 ["APK",task] if ["install","launch","remove-keep","remove-delete"].contains(task)=>{
    if !has_runtime_pack("android","zuno-droidprofile"){return Err("Android runtime pack is unavailable".into());}
    if *task!="install"&&!apk_registered(){return Err("Install Notepad first".into());}
    for operation in ["install","launch","remove-keep","remove-delete"] {
        if unit_busy(&format!("zuno-apk@{operation}.service"))? {return Err("Android app operation in progress".into());}
    }
    command("/usr/bin/systemctl",&["start","--no-block",&format!("zuno-apk@{task}.service")])?;
    Ok("Android app request accepted".into())
 },
 ["ANDROID",task] if ["launch","stop"].contains(task)=>{
 if *task=="launch" && !has_runtime_pack("android", "zuno-droidprofile") {return Err("Android runtime pack is unavailable".into());}
 if *task=="launch" && std::path::Path::new("/run/zuno-android/user/ready").exists(){
    return command("/usr/bin/systemctl",&["start","--no-block","zuno-apk@settings.service"]);
 }
 let operation=if *task=="launch"{"start"}else{"stop"};
 command("/usr/bin/systemctl",&[operation,"--no-block","zuno-android-settings.service"])?;
 Ok("Android session request accepted".into())},
 ["NOTEPAD",task] if ["prepare","launch","stop","remove"].contains(task)=>{
 let exists=|path:&str|std::path::Path::new(path).exists();
 let pack=has_runtime_pack("windows", "zuno-winprofile");
 if !exists("/usr/lib/zunoos/zuno-compat")||(!exists("/usr/lib/wine/wine64")&&!pack){return Err("The optional editor runtime is not available in this profile".into());}
 if *task=="stop"{return command("/usr/bin/systemctl",&["stop","zuno-notepad@launch.service","zuno-notepad@reopen.service"]);}
 let active=|unit:&str|command("/usr/bin/systemctl",&["show","--property=ActiveState","--value",unit]).is_ok_and(|s|["activating","active","deactivating"].contains(&s.trim()));
 if ["zuno-notepad@prepare.service","zuno-notepad@remove.service"].iter().any(|u|active(u)){return Err("An editor setup operation is already running".into());}
 if ["zuno-notepad@launch.service","zuno-notepad@reopen.service"].iter().any(|u|active(u)){return Err("Close the editor before preparing or removing its runtime".into());}
 let unit=editor_unit(task).ok_or("Editor request rejected")?;command("/usr/bin/systemctl",&["start","--no-block",&unit])?;Ok("Editor request started. Refresh status to check progress.".into())},
 ["VOLUME",level]=>{let n=level.parse::<u8>().map_err(|_|"Invalid volume")?;if n>100{return Err("Invalid volume".into());}command("/usr/bin/amixer",&["-M","-c","0","sset","Master",&format!("{n}%")])},
 ["MUTE"]=>command("/usr/bin/amixer",&["-M","-c","0","sset","Master","toggle"]),
 ["WIFI",interface,ssid,secret] if iface(interface)=>{
 let ssid=unhex(ssid)?;let secret=unhex(secret)?;if ssid.is_empty()||ssid.len()>32||!(8..=63).contains(&secret.len()){return Err("Use a 1-32 byte SSID and 8-63 byte WPA2 password".into());}
 let mut p=Command::new("/usr/bin/timeout").args(["5","/usr/bin/wpa_passphrase",&ssid]).stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::null()).spawn().map_err(|_|"Wi-Fi configuration failed")?;
 p.stdin.take().unwrap().write_all(format!("{secret}\n").as_bytes()).map_err(|_|"Wi-Fi configuration failed")?;
 let o=p.wait_with_output().map_err(|_|"Wi-Fi configuration failed")?;if !o.status.success(){return Err("Wi-Fi configuration failed".into());}
 let cfg=String::from_utf8(o.stdout).map_err(|_|"Wi-Fi configuration failed")?.lines().filter(|l|!l.trim_start().starts_with("#psk=")).collect::<Vec<_>>().join("\n");
 let _lock=wifi_lock()?;write_private("wifi.conf",cfg.as_bytes())?;write_private("wifi.env",format!("ZUNO_WIFI_INTERFACE={interface}\n").as_bytes())?;
 wifi_intent(true,interface)?;command("/usr/bin/systemctl",&["restart","zuno-wifi.service"])?;command("/usr/bin/networkctl",&["reconfigure",interface])?;Ok("Connection requested. Refresh to check the address.".into())},
 ["DISCONNECT"]=>{let _lock=wifi_lock()?;wifi_intent(false,"")?;command("/usr/bin/systemctl",&["stop","zuno-wifi.service"])},
 ["REMOVESTATE","NPP",task] if cfg!(target_arch="aarch64")=>fex_editor::removal_state(task),
 ["NPPSTATE"] if cfg!(target_arch="aarch64")=>fex_editor::state(),
 ["NPP",task] if cfg!(target_arch="aarch64")=>fex_editor::action(task),
 ["ZIPSTATE"]=>{
    Ok(if zip_busy("guided")?{"Installing"}else if zip_installed(){"Installed"}else{"Incomplete"}.into())},
 ["WINDOWS",task] if ["install","guided","launch","uninstall","remove-keep","remove-delete","stop"].contains(task)=>{
 if cfg!(target_arch="aarch64") && windows_runtime::busy()? {return Err("Windows support is changing".into());}
 if !windows_available(task){return Err("Windows support unavailable. Open a supported installer in Files.".into());}
 if *task=="stop"{command("/usr/bin/systemctl",&["stop","zuno-windows@launch.service"])}else{
 for operation in ["install","guided","uninstall","remove-keep","remove-delete"] {
    if zip_busy(operation)? {return Err("A Windows installation operation is already running".into());}
 }
 if *task!="launch"{let _=command("/usr/bin/systemctl",&["stop","zuno-windows@launch.service"]);}
 command("/usr/bin/systemctl",&["start","--no-block",&format!("zuno-windows@{task}.service")])?;Ok("Request started. Refresh status before the next operation.".into())}},
 ["POWER",task,"CONFIRM"] if ["poweroff","reboot","suspend"].contains(task)=>command("/usr/bin/systemctl",&[*task]),
 _=>Err("Request rejected".into())
 }
}
fn serve(mut s:UnixStream){
 let mut c=Cred{pid:0,uid:0,gid:0};let mut n=std::mem::size_of::<Cred>() as u32;
 if unsafe{getsockopt(s.as_raw_fd(),1,17,&mut c,&mut n)}!=0||c.uid!=996{let _=s.write_all(b"ERR\nAccess denied\n");return;}
 let _=s.set_read_timeout(Some(Duration::from_secs(2)));let _=s.set_write_timeout(Some(Duration::from_secs(2)));
 let mut b=Vec::new();for _ in 0..1024{let mut x=[0];if s.read_exact(&mut x).is_err(){return;}if x[0]==b'\n'{break;}if x[0]==0{return;}b.push(x[0]);}
 let result=std::str::from_utf8(&b).map_err(|_|"Invalid encoding".into()).and_then(|wire|session_admission::request(wire).ok_or("Sign in again; stale session request rejected".into())).and_then(action);
 let response=match result{Ok(s)=>format!("OK\n{s}\n"),Err(s)=>format!("ERR\n{s}\n")};let _=s.write_all(response.as_bytes());
}
fn main(){if std::env::var("LISTEN_FDS").ok().as_deref()!=Some("1")||std::env::var("LISTEN_PID").ok().and_then(|s|s.parse::<u32>().ok())!=Some(std::process::id()){eprintln!("Socket activation required");std::process::exit(64);}
 let listener=unsafe{UnixListener::from_raw_fd(3)};
 loop{let mut p=Poll{fd:listener.as_raw_fd(),events:1,revents:0};if unsafe{poll(&mut p,1,30000)}<=0{break;}if let Ok((s,_))=listener.accept(){serve(s);}}
}
#[cfg(test)] mod tests{use super::*;
 #[test] fn input_rejection(){for s in ["0","zz","0a","00","c3","éa"]{assert!(unhex(s).is_err());}assert_eq!(unhex("636166c3a9").unwrap(),"café");}
 #[test] fn nofollow_rejects_symlink(){use std::os::unix::fs::symlink;let root=std::env::temp_dir().join(format!("zuno-controls-nofollow-{}",std::process::id()));fs::create_dir(&root).unwrap();let target=root.join("target");let link=root.join("link");fs::write(&target,b"unchanged").unwrap();symlink(&target,&link).unwrap();assert!(fs::OpenOptions::new().write(true).custom_flags(NO_FOLLOW).open(&link).is_err());assert_eq!(fs::read(&target).unwrap(),b"unchanged");fs::remove_dir_all(root).unwrap();}
 #[test] fn editor_requests(){for t in ["prepare","launch","remove"]{assert!(editor_unit(t).is_some());}for t in ["","sh","../launch","launch.service","launch\tremove","reopen"]{assert!(editor_unit(t).is_none());}}
 #[cfg(target_arch="aarch64")]
 #[test] fn arm_guided_only(){assert!(!windows_available("install"));assert!(action("WINDOWS\tinstall").is_err());}
 #[test] fn launch_failure_is_reported(){let m=launch_failed("Mousepad");assert!(m.starts_with("Mousepad did not start"));assert!(!m.contains("completed"));}
 #[test] fn command_boundary(){for s in ["WINRUNTIME\tinstall","WINRUNTIME\tremove","WINRUNTIME\tdelete\tCONFIRM","WINRUNTIME\tinstall\tCONFIRM\textra","VOLUME\t101","VOLUME\t-1","VOLUME\t5;id","POWER\tpoweroff","WINDOWS\tsh","NOTEPAD\tsh","NOTEPAD\tlaunch\textra","STATUS\textra", "SYSTEM\textra", "SYSTEM\t../../etc/shadow", "WIFI\t../../tmp\t61\t62"]{assert!(action(s).is_err());}}
}
