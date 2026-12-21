//! Signed desktop update controller; RAUC owns signatures and slot writes.
#[cfg(target_arch = "aarch64")]
const NO_FOLLOW: i32 = 0x8000;
#[cfg(not(target_arch = "aarch64"))]
const NO_FOLLOW: i32 = 0x20000;
use std::{
    fs,
    io::Write,
    os::{fd::AsRawFd, unix::fs::OpenOptionsExt},
    path::Path,
    process::{Command, Stdio},
    time::{Duration, Instant},
};
unsafe extern "C" {
    fn geteuid() -> u32;
    fn flock(fd: i32, op: i32) -> i32;
}
fn command(program: &str, args: &[&str]) -> Result<String, String> {
    let o = Command::new("/usr/bin/timeout")
        .args(["8", program])
        .args(args)
        .stdin(Stdio::null())
        .output()
        .map_err(|_| "command unavailable")?;
    if o.status.success() {
        Ok(String::from_utf8_lossy(&o.stdout).into_owned())
    } else {
        Err(format!(
            "{program} failed ({}): {}",
            o.status,
            String::from_utf8_lossy(&o.stderr)
                .chars()
                .filter(|c| !c.is_control() || *c == '\n')
                .take(2048)
                .collect::<String>()
        ))
    }
}
fn slot(cmdline: &str) -> Option<&str> {
    let mut values = cmdline
        .split_whitespace()
        .filter_map(|v| v.strip_prefix("rauc.slot="));
    let s = values.next()?;
    if values.next().is_none() && ["A", "B"].contains(&s) {
        Some(s)
    } else {
        None
    }
}
fn bundle_name(s: &str) -> bool {
    !s.is_empty()
        && s.len() <= 64
        && s.ends_with(".raucb")
        && s.bytes()
            .all(|c| c.is_ascii_alphanumeric() || b"._-".contains(&c))
        && !s.starts_with('.')
}
fn log(s: &str) {
    println!("ZUNO_M9 {s}");
    std::io::stdout().flush().ok();
}
fn guard() -> Result<String, String> {
    if unsafe { geteuid() } != 0
        || fs::read_to_string("/etc/zunoos-m9").unwrap_or_default()
            != "disposable-qemu-storage-only\n"
    {
        return Err("M9 test environment required".into());
    }
    let cmdline = fs::read_to_string("/proc/cmdline").map_err(|_| "cmdline unavailable")?;
    if !cmdline.split_whitespace().any(|s| s == "zuno.m9=1") {
        return Err("M9 boot marker required".into());
    }
    let current = slot(&cmdline).ok_or("invalid boot slot")?.to_string();
    let mounts = fs::read_to_string("/proc/mounts").map_err(|_| "mounts unavailable")?;
    let ro = mounts.lines().any(|l| {
        let f = l.split_whitespace().collect::<Vec<_>>();
        f.len() > 3 && f[1] == "/" && f[2] == "squashfs" && f[3].split(',').any(|x| x == "ro")
    });
    if !ro || !Path::new("/state/inbox").is_dir() {
        return Err("read-only slots and separate state required".into());
    }
    // Never let a boot-slot label mismatch direct RAUC onto the mounted system.
    let active_label = format!("/dev/disk/by-partlabel/ZUNO_ROOT_{current}");
    let inactive = if current == "A" { "B" } else { "A" };
    let other_label = format!("/dev/disk/by-partlabel/ZUNO_ROOT_{inactive}");
    let active = fs::canonicalize(active_label).map_err(|_| "active device absent")?;
    let other = fs::canonicalize(other_label).map_err(|_| "inactive device absent")?;
    if active == other {
        return Err("slot devices overlap".into());
    }
    let name = active.file_name().ok_or("invalid active device")?;
    let expected = fs::read_to_string(Path::new("/sys/class/block").join(name).join("dev"))
        .map_err(|_| "active device identity absent")?;
    let info = fs::read_to_string("/proc/self/mountinfo").map_err(|_| "mount identity absent")?;
    let matches = info.lines().any(|l| {
        let f = l.split_whitespace().collect::<Vec<_>>();
        f.len() > 5 && f[4] == "/" && f[2] == expected.trim()
    });
    if !matches {
        return Err("boot label does not match mounted root device".into());
    }
    Ok(current)
}
fn idle() {
    // Never terminate a still-running installation merely because its client exited.
    if command(
        "/usr/bin/busctl",
        &[
            "get-property",
            "de.pengutronix.rauc",
            "/",
            "de.pengutronix.rauc.Installer",
            "Operation",
        ],
    )
    .is_ok_and(|s| s.trim() == "s \"idle\"")
    {
        let _ = command("/usr/bin/systemctl", &["stop", "rauc.service"]);
    }
}

// RAUC status enumerates every slot before Mark. Confirm directly through the
// documented Mark RPC instead, validating the returned slot identity.
fn mark_reply(reply: &str, current: &str) -> bool {
    let slot = match current { "A" => "rootfs.0", "B" => "rootfs.1", _ => return false };
    let prefix = format!("ss \"{slot}\" ");
    let Some(message) = reply.trim().strip_prefix(&prefix) else { return false };
    let Some(body) = message.strip_prefix('"') else { return false };
    let mut escaped = false;
    let mut chars = body.chars();
    while let Some(c) = chars.next() {
        if c.is_control() { return false; }
        if escaped { escaped = false; continue; }
        if c == '\\' { escaped = true; continue; }
        if c == '"' { return chars.as_str().trim().is_empty(); }
    }
    false
}
fn confirm(current: &str) -> Result<(), String> {
    let reply = command("/usr/bin/busctl", &["call", "de.pengutronix.rauc", "/",
        "de.pengutronix.rauc.Installer", "Mark", "ss", "good", "booted"])?;
    if !mark_reply(&reply, current) { return Err("confirmation slot reply mismatch".into()); }
    log(&format!("CONFIRM_MARKED slot={current} direct_dbus=1"));
    Ok(())
}

fn health(current: &str) -> Result<(), String> {
    // M10 built-ins are authenticated by the OS slot and verified before confirmation.
    let builtin = match fs::read_to_string("/etc/zunoos-desktop-profile") {
        Ok(profile) if profile == "slot-native-v1\n" => command("/usr/bin/zuno-app-runtime", &["verify"]).is_ok(),
        Ok(_) => false,
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => true, // Legacy M9 root.
        Err(_) => false,
    };
    let version =
        fs::read_to_string("/usr/lib/zunoos/system-version").map_err(|_| "version unavailable")?;
    let start = Instant::now();
    while start.elapsed() < Duration::from_secs(45) {
        let frame = command(
            "/usr/bin/journalctl",
            &[
                "-b",
                "-u",
                "zuno-session.service",
                "-n",
                "200",
                "--no-pager",
                "-o",
                "cat",
            ],
        )
        .is_ok_and(|s| s.contains("ZUNO_M8 FRAME"));
        let ping = command(
            "/usr/bin/busctl",
            &[
                "call",
                "org.zunoos.Platform1",
                "/org/zunoos/Platform1",
                "org.zunoos.Platform1",
                "Ping",
            ],
        )
        .is_ok();
        let data = fs::read_to_string("/state/user/persistence-token")
            .is_ok_and(|s| s == "ZUNO_M9_PERSISTENT_DATA_V1\n")
            && fs::read_to_string("/state/schema").is_ok_and(|s| s == "1\n");
        if frame && ping && data && builtin {
            // A cold on-demand RAUC service can miss the short command deadline.
            // Confirmation is idempotent: retry within the existing health window,
            // never confirm a candidate whose desktop/data/built-in checks failed.
            if let Err(error) = confirm(current) {
                log(&format!("CONFIRM_RETRY {error}"));
                std::thread::sleep(Duration::from_millis(250));
                continue;
            }
            idle();
            log(&format!(
                "HEALTHY slot={current} version={} frame=1 rust_ipc=1 persistent_data=1 root_ro=1 builtin_verified={builtin}",
                version.trim()
            ));
            return Ok(());
        }
        std::thread::sleep(Duration::from_millis(250));
    }
    log(&format!(
        "HEALTH_FAILED slot={current} version={} reboot_for_bootloader_fallback=1",
        version.trim()
    ));
    let _ = command("/usr/bin/systemctl", &["--no-block", "reboot"]);
    Err("health deadline exceeded".into())
}
fn stage(name: &str, current: &str) -> Result<(), String> {
    if !bundle_name(name) {
        return Err("invalid bundle name".into());
    }
    let path = Path::new("/state/inbox").join(name);
    let m = fs::symlink_metadata(&path).map_err(|_| "bundle absent")?;
    if !m.is_file() || m.file_type().is_symlink() {
        return Err("bundle must be a regular file".into());
    }
    let lock = fs::OpenOptions::new()
        .create(true)
        .write(true)
        .mode(0o600)
        .custom_flags(NO_FOLLOW)
        .open("/state/update.lock")
        .map_err(|_| "lock unavailable")?;
    if unsafe { flock(lock.as_raw_fd(), 2 | 4) } != 0 {
        return Err("update already running".into());
    }
    log(&format!("STAGE_BEGIN active={current} bundle={name}"));
    let staging = Path::new("/state/rauc/local-candidate.raucb");
    let _ = fs::remove_file(staging);
    let mut input = fs::OpenOptions::new()
        .read(true)
        .custom_flags(NO_FOLLOW)
        .open(&path)
        .map_err(|_| "bundle open failed")?;
    let mut output = fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(0o600)
        .custom_flags(NO_FOLLOW)
        .open(staging)
        .map_err(|_| "staging open failed")?;
    const MAX: u64 = 512 * 1024 * 1024;
    if m.len() > MAX {
        return Err("bundle exceeds fixture staging limit".into());
    }
    let bytes = std::io::copy(&mut std::io::Read::take(&mut input, MAX + 1), &mut output)
        .map_err(|_| "staging copy failed")?;
    if bytes != m.len() || bytes > MAX {
        return Err("bundle changed during copy".into());
    }
    output.sync_all().map_err(|_| "staging sync failed")?;
    drop(output);
    log(&format!("COPY_COMPLETE bytes={bytes}"));
    let status = Command::new("/usr/bin/timeout")
        .args(["180", "/usr/bin/rauc", "install"])
        .arg(staging)
        .status()
        .map_err(|_| "installer unavailable")?;
    idle();
    let _ = fs::remove_file(staging);
    if status.success() {
        log("STAGE_COMPLETE inactive_ready=1 reboot_required=1");
        Ok(())
    } else {
        log("STAGE_REJECTED_OR_FAILED");
        Err("installation rejected or failed".into())
    }
}
fn main() {
    let result = (|| {
        let current = guard()?;
        match std::env::args().nth(1).as_deref() {
            Some("health") => health(&current),
            Some("stage") => stage(
                &std::env::args().nth(2).ok_or("bundle name required")?,
                &current,
            ),
            Some("status") => {
                log(&format!("STATUS slot={current}"));
                let s = command(
                    "/usr/bin/grub-editenv",
                    &["/boot-state/grub/grubenv", "list"],
                )?;
                print!("{s}");
                Ok(())
            }
            _ => Err("invalid operation".into()),
        }
    })();
    if let Err(e) = result {
        eprintln!("ZUNO_M9 ERROR {e}");
        std::process::exit(1);
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn confirmation_reply_requires_matching_typed_slot() {
        assert!(mark_reply("ss \"rootfs.0\" \"marked good\"\n", "A"));
        assert!(mark_reply("ss \"rootfs.1\" \"\"", "B"));
        for bad in ["ss \"rootfs.1\" \"ok\"", "s \"rootfs.0\"", "ss \"rootfs.0\"", "ss \"rootfs.0\" \"ok\" extra", "ss \"rootfs.0\" \"unterminated", "ss \"rootfs.0\" \"bad\nmessage\""] {
            assert!(!mark_reply(bad, "A"), "{bad}");
        }
        assert!(!mark_reply("ss \"rootfs.0\" \"ok\"", "C"));
    }
    #[test]
    fn slots_require_single_exact_value() {
        assert_eq!(slot("ro rauc.slot=A zuno.m9=1"), Some("A"));
        for c in [
            "",
            "rauc.slot=C",
            "rauc.slot=A rauc.slot=B",
            "rauc.slot=A/../../",
        ] {
            assert_eq!(slot(c), None);
        }
    }
    #[test]
    fn reject_untrusted_names() {
        for s in [
            "../a.raucb",
            "/tmp/a.raucb",
            ".a.raucb",
            "a.raucb;id",
            "a\n.raucb",
            "a",
            "a/ok.raucb",
        ] {
            assert!(!bundle_name(s));
        }
        assert!(bundle_name("system-v2.raucb"));
    }
}
