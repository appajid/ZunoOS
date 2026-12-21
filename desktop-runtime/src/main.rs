mod manifest;
mod session_admission;
use std::{
    env,
    fs::{self, File, OpenOptions},
    io::{self, Read, Write},
    os::{
        fd::{AsRawFd, RawFd},
        unix::{
            fs::{MetadataExt, OpenOptionsExt, PermissionsExt},
            net::{UnixListener, UnixStream},
        },
    },
    path::Path,
    process::Command,
    time::{Duration, Instant},
};
// Built-in Settings follows the signed OS slot; persistent user apps stay in /opt.
const INST: &str = "/usr/lib/zunoos/settings";
const SOCK: &str = "/run/zuno-portal/socket";
const APP_UID: u32 = 993;
// Linux aarch64 overrides the asm-generic O_NOFOLLOW value used by x86-64.
#[cfg(target_arch = "aarch64")]
const NO_FOLLOW: i32 = 0x8000;
#[cfg(not(target_arch = "aarch64"))]
const NO_FOLLOW: i32 = 0x20000;
const PICKER_UID: u32 = 996;
#[repr(C)]
struct Cred {
    pid: i32,
    uid: u32,
    gid: u32,
}
#[repr(C)]
struct Poll {
    fd: i32,
    events: i16,
    revents: i16,
}
#[repr(C)]
struct Iov {
    base: *const u8,
    len: usize,
}
#[repr(C)]
struct Msg {
    name: *const u8,
    namelen: u32,
    iov: *const Iov,
    iovlen: usize,
    control: *const u8,
    controllen: usize,
    flags: i32,
}
unsafe extern "C" {
    fn geteuid() -> u32;
    fn getsockopt(fd: i32, level: i32, opt: i32, v: *mut Cred, len: *mut u32) -> i32;
    fn poll(p: *mut Poll, n: usize, timeout: i32) -> i32;
    fn sendmsg(fd: i32, m: *const Msg, flags: i32) -> isize;
}
fn root() -> Result<(), String> {
    if unsafe { geteuid() } != 0 {
        Err("root required".into())
    } else {
        Ok(())
    }
}
fn trusted(path: &Path, max: u64) -> Result<File, String> {
    let f = OpenOptions::new()
        .read(true)
        .custom_flags(NO_FOLLOW | 0x80000)
        .open(path)
        .map_err(|e| e.to_string())?;
    let m = f.metadata().map_err(|e| e.to_string())?;
    if !m.is_file() || m.uid() != 0 || m.mode() & 0o022 != 0 || m.len() > max {
        return Err("untrusted file metadata".into());
    }
    Ok(f)
}
fn arch() -> &'static str {
    if cfg!(target_arch = "aarch64") {
        "arm64"
    } else {
        "amd64"
    }
}
fn hash(p: &Path) -> Result<String, String> {
    let o = Command::new("/usr/bin/sha256sum")
        .arg(p)
        .output()
        .map_err(|e| e.to_string())?;
    if !o.status.success() {
        return Err("hash failed".into());
    }
    Ok(String::from_utf8_lossy(&o.stdout)
        .split_whitespace()
        .next()
        .ok_or("hash empty")?
        .into())
}
fn verify() -> Result<(), String> {
    let mut s = String::new();
    trusted(&Path::new(INST).join("manifest"), 4096)?
        .read_to_string(&mut s)
        .map_err(|e| e.to_string())?;
    let m = manifest::parse(&s)?;
    let p = Path::new(INST).join("zuno-settings");
    trusted(&p, 1048576)?;
    if m.arch != arch() || hash(&p)? != m.sha {
        return Err("installed payload mismatch".into());
    }
    Ok(())
}
fn install(bundle: &Path) -> Result<(), String> {
    root()?;
    let mut s = String::new();
    trusted(&bundle.join("manifest"), 4096)?
        .read_to_string(&mut s)
        .map_err(|e| e.to_string())?;
    let m = manifest::parse(&s)?;
    if m.arch != arch() {
        return Err("wrong native architecture".into());
    }
    if Path::new(INST).exists() {
        verify()?;
        let old =
            fs::read_to_string(Path::new(INST).join("manifest")).map_err(|e| e.to_string())?;
        if old != s {
            return Err("version already installed with different manifest".into());
        }
        println!("M5_INSTALL idempotent=1");
        return Ok(());
    }
    let parent = Path::new(INST).parent().unwrap();
    fs::create_dir_all(parent).map_err(|e| e.to_string())?;
    let stage = parent.join(format!(".install-{}", std::process::id()));
    fs::create_dir(&stage).map_err(|e| e.to_string())?;
    let result = (|| {
        let mut src = trusted(&bundle.join("zuno-settings"), 1048576)?;
        let p = stage.join("zuno-settings");
        let mut out = OpenOptions::new()
            .write(true)
            .create_new(true)
            .mode(0o755)
            .open(&p)
            .map_err(|e| e.to_string())?;
        io::copy(&mut src, &mut out).map_err(|e| e.to_string())?;
        out.sync_all().map_err(|e| e.to_string())?;
        if hash(&p)? != m.sha {
            return Err("bundle digest mismatch".into());
        }
        let mut mf = OpenOptions::new()
            .write(true)
            .create_new(true)
            .mode(0o644)
            .open(stage.join("manifest"))
            .map_err(|e| e.to_string())?;
        mf.write_all(s.as_bytes()).map_err(|e| e.to_string())?;
        mf.sync_all().map_err(|e| e.to_string())?;
        File::open(&stage)
            .and_then(|f| f.sync_all())
            .map_err(|e| e.to_string())?;
        fs::rename(&stage, INST).map_err(|e| e.to_string())?;
        File::open(parent)
            .and_then(|f| f.sync_all())
            .map_err(|e| e.to_string())?;
        println!("M5_INSTALL idempotent=0");
        Ok(())
    })();
    if stage.exists() {
        let _ = fs::remove_dir_all(stage);
    }
    result
}
fn system(action: &str, unit: &str) -> Result<(), String> {
    let s = Command::new("/usr/bin/systemctl")
        .args([action, unit])
        .status()
        .map_err(|e| e.to_string())?;
    if s.success() {
        Ok(())
    } else {
        Err(format!("systemd {action} failed"))
    }
}
fn uid(s: &UnixStream) -> Result<u32, String> {
    let mut c = Cred {
        pid: 0,
        uid: 0,
        gid: 0,
    };
    let mut n = std::mem::size_of::<Cred>() as u32;
    let r = unsafe { getsockopt(s.as_raw_fd(), 1, 17, &mut c, &mut n) };
    if r != 0 || n as usize != std::mem::size_of::<Cred>() {
        Err("peer credentials".into())
    } else {
        Ok(c.uid)
    }
}
fn read_line(s: &mut UnixStream) -> Result<String, String> {
    s.set_read_timeout(Some(Duration::from_millis(250)))
        .map_err(|e| e.to_string())?;
    let mut out = Vec::new();
    for _ in 0..128 {
        let mut b = [0];
        s.read_exact(&mut b).map_err(|e| e.to_string())?;
        if b[0] == b'\n' {
            return String::from_utf8(out).map_err(|_| "encoding".into());
        }
        out.push(b[0]);
    }
    Err("request too large".into())
}
fn grant(s: &UnixStream, fd: RawFd) -> Result<(), String> {
    // Linux LP64 cmsghdr: 16 byte header + 4 byte descriptor, padded to 24.
    let mut c = [0usize; 3];
    c[0] = 20;
    c[1] = 1usize | (1usize << 32);
    unsafe {
        std::ptr::write_unaligned(c.as_mut_ptr().cast::<u8>().add(16).cast::<i32>(), fd);
    }
    let data = b"F";
    let v = Iov {
        base: data.as_ptr(),
        len: 1,
    };
    let m = Msg {
        name: std::ptr::null(),
        namelen: 0,
        iov: &v,
        iovlen: 1,
        control: c.as_ptr().cast(),
        controllen: 24,
        flags: 0,
    };
    if unsafe { sendmsg(s.as_raw_fd(), &m, 0x4000) } != 1 {
        Err("grant client disconnected".into())
    } else {
        Ok(())
    }
}
fn shell_action(uid: u32, request: &str) -> Option<&'static str> {
    if uid != PICKER_UID {
        return None;
    }
    match request {
        "LAUNCH 1" => Some("restart"),
        "STOP 1" => Some("stop"),
        _ => None,
    }
}
#[cfg(test)]
mod shell_tests {
    use super::*;
    #[test]
    fn launch() {
        assert_eq!(shell_action(996, "LAUNCH 1"), Some("restart"));
    }
    #[test]
    fn stop() {
        assert_eq!(shell_action(996, "STOP 1"), Some("stop"));
    }
    #[test]
    fn app_cannot_launch() {
        assert_eq!(shell_action(993, "LAUNCH 1"), None);
        assert_eq!(shell_action(994, "LAUNCH 1"), None);
    }
    #[test]
    fn app_cannot_stop() {
        assert_eq!(shell_action(993, "STOP 1"), None);
        assert_eq!(shell_action(994, "STOP 1"), None);
    }
    #[test]
    fn strict_version() {
        for s in [
            "LAUNCH 2",
            "STOP 2",
            "LAUNCH 1 ",
            "LAUNCH ../x",
            "",
            "LAUNCH 1;id",
        ] {
            assert_eq!(shell_action(996, s), None);
        }
    }
}
fn portal() -> Result<(), String> {
    root()?;
    let _ = fs::remove_file(SOCK);
    let l = UnixListener::bind(SOCK).map_err(|e| e.to_string())?;
    fs::set_permissions(SOCK, fs::Permissions::from_mode(0o666)).map_err(|e| e.to_string())?;
    let mut pending: Option<(UnixStream, Instant)> = None;
    println!("M5_PORTAL_READY");
    loop {
        if pending
            .as_ref()
            .is_some_and(|(_, t)| t.elapsed() >= Duration::from_secs(30))
        {
            if let Some((mut s, _)) = pending.take() {
                let _ = s.write_all(b"C");
                let _ = system("stop", "zuno-picker.service");
                println!("M5_PORTAL_TIMEOUT");
            }
        }
        let timeout = pending
            .as_ref()
            .map(|(_, t)| 30000_i32.saturating_sub(t.elapsed().as_millis().min(30000) as i32))
            .unwrap_or(-1);
        let mut polls = [
            Poll {
                fd: l.as_raw_fd(),
                events: 1,
                revents: 0,
            },
            Poll {
                fd: pending.as_ref().map(|(s, _)| s.as_raw_fd()).unwrap_or(-1),
                events: 0x2000,
                revents: 0,
            },
        ];
        let r = unsafe { poll(polls.as_mut_ptr(), 2, timeout) };
        if polls[1].revents & (0x2000 | 0x10 | 0x8) != 0 {
            pending.take();
            let _ = system("stop", "zuno-picker.service");
            println!("M5_PORTAL_REVOKED client-exit");
        }
        if r > 0 && polls[0].revents & 1 == 0 {
            continue;
        }
        if r < 0 {
            if io::Error::last_os_error().kind() == io::ErrorKind::Interrupted {
                continue;
            }
            return Err("portal poll".into());
        }
        if r == 0 {
            if let Some((mut s, _)) = pending.take() {
                let _ = s.write_all(b"C");
                let _ = system("stop", "zuno-picker.service");
                println!("M5_PORTAL_TIMEOUT");
            }
            continue;
        }
        let (mut s, _) = l.accept().map_err(|e| e.to_string())?;
        s.set_write_timeout(Some(Duration::from_millis(250)))
            .map_err(|e| e.to_string())?;
        let peer = uid(&s)?;
        let wire = read_line(&mut s).unwrap_or_default();
        let Some(req)=session_admission::request(&wire) else{let _=s.write_all(b"D");continue;};
        if let Some(action) = shell_action(peer, req) {
            let ready = if action == "restart" {
                system("start", "zuno-first-app.service")
            } else {
                Ok(())
            };
            let result = ready
                .and_then(|_| verify())
                .and_then(|_| system(action, "zuno-app.service"));
            let _ = s.write_all(if result.is_ok() { b"A" } else { b"E" });
            println!("M6_SHELL_ACTION action={action} ok={}", result.is_ok());
        } else if peer == APP_UID && req == "OPEN 1" {
            if pending.is_some() {
                let _ = s.write_all(b"B");
                println!("M5_PORTAL_BUSY");
                continue;
            }
            verify()?;
            system("start", "zuno-picker.service")?;
            pending = Some((s, Instant::now()));
            println!("M5_PICKER_REQUEST");
        } else if peer == PICKER_UID && ["SELECT welcome.txt", "CANCEL"].contains(&req) {
            if let Some((mut app, _)) = pending.take() {
                let _ = system("stop", "zuno-picker.service");
                if req == "CANCEL" {
                    let _ = app.write_all(b"C");
                    println!("M5_PORTAL_CANCEL");
                } else {
                    let f = trusted(Path::new("/var/lib/zuno-documents/welcome.txt"), 65536)?;
                    match grant(&app, f.as_raw_fd()) {
                        Ok(()) => println!("M5_PORTAL_GRANTED file=welcome.txt readonly=1"),
                        Err(e) => println!("M5_PORTAL_REVOKED {e}"),
                    };
                }
            } else {
                let _ = s.write_all(b"D");
                println!("M5_PORTAL_DENIED no-pending");
            }
        } else {
            let _ = s.write_all(b"D");
            println!("M5_PORTAL_DENIED uid={peer}");
        }
    }
}
fn main() {
    let args: Vec<_> = env::args().collect();
    let result: Result<(), String> = (|| {
        match args.get(1).map(String::as_str) {
   Some("probe") if args.len()==3 => {
    let mut s=UnixStream::connect(SOCK).map_err(|e|e.to_string())?;
    s.set_read_timeout(Some(Duration::from_secs(2))).map_err(|e|e.to_string())?;
    s.write_all(format!("{}\n",args[2]).as_bytes()).map_err(|e|e.to_string())?;
    let mut b=[0];s.read_exact(&mut b).map_err(|e|e.to_string())?;
    if b!=*b"D" {return Err("probe not denied".into());}
    println!("M5_PROBE_DENIED uid={} request={}",unsafe{geteuid()},args[2]);Ok(())
   },
   Some("validate") if args.len()==3 => {
    let s=fs::read_to_string(&args[2]).map_err(|e|e.to_string())?;
    manifest::parse(&s)?;println!("M5_MANIFEST_VALID");Ok(())
   },
   Some("install") if args.len()==3 => install(Path::new(&args[2])),
   Some("verify") if args.len()==2 => verify(),
   Some("launch")|Some("restore") if args.len()==2 => {
    root()?;verify()?;
    if args[1]=="restore" {system("stop","zuno-app.service")?;}
    system("start","zuno-app.service")?;
    println!("M5_LIFECYCLE action={}",args[1]);Ok(())
   },
   Some("stop") if args.len()==2 => {
    root()?;system("stop","zuno-app.service")?;println!("M5_LIFECYCLE action=stop");Ok(())
   },
   Some("portal") if args.len()==2 => portal(),
   _ => Err("usage: zuno-app-runtime validate FILE | install BUNDLE | verify | launch | stop | restore | portal | probe REQUEST".into())
  }
    })();
    if let Err(e) = result {
        eprintln!("M5_RUNTIME_ERROR {e}");
        std::process::exit(1);
    }
}

#[cfg(all(test, target_os = "linux"))]
mod linux_tests {
    use super::*;
    #[test]
    fn nofollow_rejects_symlink() {
        use std::os::unix::fs::symlink;
        let d = std::env::temp_dir().join(format!("zuno-nofollow-test-{}", std::process::id()));
        fs::create_dir(&d).unwrap();
        fs::write(d.join("real"), b"test").unwrap();
        symlink("real", d.join("link")).unwrap();
        assert!(OpenOptions::new()
            .read(true)
            .custom_flags(NO_FOLLOW)
            .open(d.join("real"))
            .is_ok());
        assert_eq!(
            OpenOptions::new()
                .read(true)
                .custom_flags(NO_FOLLOW)
                .open(d.join("link"))
                .unwrap_err()
                .raw_os_error(),
            Some(40)
        );
        fs::remove_dir_all(d).unwrap();
    }
}
