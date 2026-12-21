//! Signed desktop update controller; RAUC owns signatures and slot writes.
#[cfg(target_arch = "aarch64")]
const NO_FOLLOW: i32 = 0x8000;
#[cfg(not(target_arch = "aarch64"))]
const NO_FOLLOW: i32 = 0x20000;
use std::{
    fs,
    io::{Read, Write},
    os::{fd::AsRawFd, unix::fs::OpenOptionsExt},
    path::Path,
    process::{Command, Stdio},
    time::{Duration, Instant},
};
unsafe extern "C" {
    fn geteuid() -> u32;
    fn posix_fadvise(fd: i32, offset: i64, len: i64, advice: i32) -> i32;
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

const BOOTCHECK: &str = "/usr/lib/zunoos/zuno-bootcheck";
fn other(slot: &str) -> Result<&'static str, String> {
    match slot { "A" => Ok("B"), "B" => Ok("A"), _ => Err("invalid slot".into()) }
}
// GRUB reads these values itself, so its own file is the proof, not RAUC's reply.
fn boot_state(env: &str, slot: &str) -> Option<(bool, bool, bool)> {
    let get = |key: &str| {
        let mut found = env.lines().filter_map(|l| l.strip_prefix(key)?.strip_prefix('='));
        let value = found.next()?;
        found.next().is_none().then_some(value)
    };
    let flag = |key: &str| match get(key)? { "0" => Some(false), "1" => Some(true), _ => None };
    let order = get("ORDER")?;
    if !["A B", "B A"].contains(&order) || !["A", "B"].contains(&slot) { return None; }
    Some((order.starts_with(slot), flag(&format!("{slot}_OK"))?, flag(&format!("{slot}_TRY"))?))
}
fn read_boot_state(slot: &str) -> Result<(bool, bool, bool), String> {
    let env = command("/usr/bin/grub-editenv", &["/boot-state/grub/grubenv", "list"])?;
    boot_state(&env, slot).ok_or("boot state unreadable".into())
}
// "other" is always the slot this system did not start from.
fn mark_other(state: &str, target: &str) -> Result<(), String> {
    let mut last = String::new();
    for _ in 0..5 {
        match command("/usr/bin/busctl", &["call", "de.pengutronix.rauc", "/",
            "de.pengutronix.rauc.Installer", "Mark", "ss", state, "other"]) {
            Ok(reply) if mark_reply(&reply, target) => {
                fs::File::open("/boot-state").and_then(|f| f.sync_all()).map_err(|_| "boot state sync failed")?;
                return Ok(());
            }
            Ok(_) => return Err("slot marking reply mismatch".into()),
            Err(error) => last = error, // Cold service start; the request is idempotent.
        }
        std::thread::sleep(Duration::from_millis(500));
    }
    Err(last)
}
fn bootcheck(args: &[&str], target: &str) -> Result<(), String> {
    let status = Command::new(BOOTCHECK).args(args).stdin(Stdio::null()).status();
    if status.is_ok_and(|s| s.success()) { Ok(()) } else { Err(format!("slot {target} record or payload refused")) }
}
// Order matters. The target is unbootable before its record or contents change,
// and becomes bootable only after the written partition matched the record.
fn install_slot(staging: &Path, target: &str) -> Result<(), String> {
    let bundle = staging.to_str().ok_or("invalid staging path")?;
    mark_other("bad", target)?;
    if read_boot_state(target)?.1 { return Err("target slot still bootable".into()); }
    log(&format!("TARGET_DISABLED slot={target}"));
    bootcheck(&["write-record", target, bundle], target)?;
    log(&format!("RECORD_WRITTEN slot={target}"));
    // This service owns the RAUC client until its real result. A caller deadline
    // must not orphan an in-flight install, release its lock or unlink its bundle.
    let done = Command::new("/usr/bin/rauc").args(["-c", "/etc/rauc/system.conf", "install"]).arg(staging).status();
    if !done.is_ok_and(|s| s.success()) { return Err("installation rejected or failed".into()); }
    // Requires activate-installed=false in system.conf.
    if read_boot_state(target)?.1 { return Err("slot was activated before verification".into()); }
    log(&format!("PAYLOAD_WRITTEN slot={target}"));
    bootcheck(&["verify-slot", target], target)?;
    log(&format!("PAYLOAD_VERIFIED slot={target}"));
    mark_other("active", target)?;
    if read_boot_state(target)? != (true, true, false) { return Err("slot activation not confirmed".into()); }
    log(&format!("TARGET_ACTIVE slot={target}"));
    Ok(())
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
// Bound the dirty file pages charged to the 64 MiB transient service.
fn stage_bundle(input: &mut fs::File, output: &mut fs::File, expected: u64) -> Result<u64, String> {
    const SYNC_INTERVAL: u64 = 2 * 1024 * 1024;
    let mut buffer = [0u8; 65536];
    let mut written = 0;
    let mut synced = 0;
    loop {
        let count = match input.read(&mut buffer) {
            Err(e) if e.kind() == std::io::ErrorKind::Interrupted => continue,
            result => result.map_err(|_| "staging read failed")?,
        };
        if count == 0 {
            break;
        }
        written += count as u64;
        if written > expected {
            return Err("bundle changed during copy".into());
        }
        output.write_all(&buffer[..count]).map_err(|_| "staging write failed")?;
        if written - synced >= SYNC_INTERVAL {
            output.sync_data().map_err(|_| "staging sync failed")?;
            for fd in [input.as_raw_fd(), output.as_raw_fd()] {
                // POSIX_FADV_DONTNEED is an optional cache hint on Linux.
                unsafe { posix_fadvise(fd, synced as i64, (written - synced) as i64, 4); }
            }
            synced = written;
        }
    }
    if written != expected {
        return Err("bundle changed during copy".into());
    }
    output.sync_all().map_err(|_| "staging sync failed")?;
    Ok(written)
}
fn install_worker(name: &str, current: &str, request: &str) -> Result<(), String> {
    if !request_id(request) { return Err("invalid request ID".into()); }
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
    if !rauc_idle()? { return Err("installer already busy; retained candidate unchanged".into()); }
    receipt_write(request, current, "pending")?;
    log(&format!("INSTALL_WORKER_BEGIN active={current} bundle={name}"));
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
    let bytes = stage_bundle(&mut input, &mut output, m.len())?;
    drop(output);
    log(&format!("COPY_COMPLETE bytes={bytes}"));
    log("TRUST_VERIFY_BEGIN");
    let verified = Command::new("/usr/lib/zunoos/zuno-trust").arg("verify-staged").stdin(Stdio::null()).status();
    if !verified.as_ref().is_ok_and(|s| s.success()) {
        receipt_write(request, current, "failed")?;
        fs::remove_file(staging).map_err(|_| "rejected staging cleanup failed")?;
        fs::File::open("/state/rauc").and_then(|f| f.sync_all()).map_err(|_| "rejected staging cleanup sync failed")?;
        log("TRUST_REFUSED inactive_slot_untouched=1");
        return Err("trust admission refused".into());
    }
    log("TRUST_VERIFIED");
    let result = install_slot(staging, other(current)?);
    if !rauc_idle()? {
        return Err("installer result uncertain; candidate retained".into());
    }
    receipt_write(request, current, if result.is_ok() { "ready" } else { "failed" })?;
    idle();
    let _ = fs::remove_file(staging);
    match result {
        Ok(()) => { log("INSTALL_WORKER_COMPLETE verified_exit=0"); Ok(()) }
        Err(error) => { log("INSTALL_WORKER_FAILED"); Err(error) }
    }
}
fn request_id(s: &str) -> bool {
    s.len() == 32 && s.bytes().all(|b| b.is_ascii_hexdigit() && !b.is_ascii_uppercase())
}
fn receipt_parse(s: &str) -> Option<(&str, &str, &str)> {
    let mut f = s.split_whitespace();
    let id = f.next()?; let slot = f.next()?; let state = f.next()?;
    if request_id(id) && ["A", "B"].contains(&slot)
        && ["pending", "ready", "failed"].contains(&state) && f.next().is_none() {
        Some((id, slot, state))
    } else { None }
}
fn receipt_write(id: &str, current: &str, state: &str) -> Result<(), String> {
    let line = format!("{id} {current} {state}\n");
    if receipt_parse(&line).is_none() { return Err("invalid receipt".into()); }
    let path = format!("/state/rauc/update-receipt-{id}.tmp");
    let mut file = fs::OpenOptions::new().write(true).create_new(true)
        .mode(0o600).custom_flags(NO_FOLLOW).open(&path).map_err(|_| "receipt create failed")?;
    file.write_all(line.as_bytes()).and_then(|_| file.sync_all()).map_err(|_| "receipt sync failed")?;
    fs::rename(&path, "/state/rauc/update-receipt").map_err(|_| "receipt replace failed")?;
    fs::File::open("/state/rauc").and_then(|f| f.sync_all()).map_err(|_| "receipt directory sync failed")?;
    Ok(())
}
fn rauc_idle() -> Result<bool, String> {
    command("/usr/bin/busctl", &["get-property", "de.pengutronix.rauc", "/",
        "de.pengutronix.rauc.Installer", "Operation"])
        .and_then(|s| match s.trim() { "s \"idle\"" => Ok(true), "s \"installing\"" => Ok(false), _ => Err("unknown installer operation".into()) })
}
fn unit_active(success: bool, text: &str) -> Result<bool, String> {
    let mut load=None; let mut active=None;
    for line in text.lines() {
        if let Some(v)=line.strip_prefix("LoadState=") { if load.replace(v).is_some() { return Err("duplicate unit state".into()); } }
        else if let Some(v)=line.strip_prefix("ActiveState=") { if active.replace(v).is_some() { return Err("duplicate unit state".into()); } }
        else { return Err("invalid unit state".into()); }
    }
    match (success, load, active) {
        (_,Some("not-found"),Some("inactive")) => Ok(false),
        (true,Some("loaded"),Some("active"|"activating"|"deactivating"|"reloading")) => Ok(true),
        (true,Some("loaded"),Some("inactive"|"failed")) => Ok(false),
        _ => Err("worker state unavailable; request refused".into())
    }
}
fn worker_active() -> Result<bool, String> {
    let o=Command::new("/usr/bin/timeout").args(["8","/usr/bin/systemctl","show",
        "--property=LoadState,ActiveState","zuno-update-install.service"])
        .stdin(Stdio::null()).output().map_err(|_| "worker state unavailable")?;
    // An absent transient unit is a specific typed state, never a generic RPC error.
    // Timeout/transport failures cannot be treated as permission to start another job.
    if o.status.code()==Some(124) || o.status.code().is_none() { return Err("worker query timed out".into()); }
    unit_active(o.status.success(), &String::from_utf8_lossy(&o.stdout))
}

fn read_receipt() -> Result<String, String> {
    let path = Path::new("/state/rauc/update-receipt");
    let m = fs::symlink_metadata(path).map_err(|_| "receipt unavailable")?;
    if !m.is_file() || m.file_type().is_symlink() || m.len() > 128 { return Err("invalid receipt file".into()); }
    fs::read_to_string(path).map_err(|_| "receipt unreadable".into())
}
// Observe the terminal receipt only after observing worker inactivity. The worker
// publishes its receipt before exiting, so an earlier pending read can be stale.
fn observe_request<R,W>(expected: Option<&str>, current: &str, mut read: R, mut active: W) -> Result<Option<String>,String>
where R: FnMut()->Result<String,String>, W: FnMut()->Result<bool,String> {
    let first=read()?;
    let (id,source,_)=receipt_parse(&first).ok_or("invalid receipt")?;
    if source!=current || expected.is_some_and(|job| job!=id) {
        return Err("installation interrupted or receipt from another request/slot; retry required".into());
    }
    if active()? { return Ok(None); }
    let stopped=read()?;
    let (job,slot,state)=receipt_parse(&stopped).ok_or("invalid receipt")?;
    if job!=id || slot!=source { return Err("receipt changed while checking worker; retry required".into()); }
    if state=="pending" { return Err("installation interrupted before confirmed result; retry required".into()); }
    Ok(Some(stopped))
}
fn terminal_receipt(s: &str, current: &str) -> Result<(),String> {
    let (_,source,state)=receipt_parse(s).ok_or("invalid receipt")?;
    if source!=current { return Err("receipt source slot changed".into()); }
    if state=="ready" && rauc_idle()? {
        idle();log("STAGE_COMPLETE inactive_ready=1 reboot_required=1");Ok(())
    } else if state=="failed" { log("STAGE_REJECTED_OR_FAILED");Err("installation rejected or failed".into()) }
    else { Err("installer result uncertain; retry required".into()) }
}
fn stage_status(current: &str) -> Result<(), String> {
    match observe_request(None,current,read_receipt,worker_active) {
        Ok(Some(s)) => terminal_receipt(&s,current),
        Ok(None) => { log("STAGE_PENDING reboot_allowed=0");Err("pending: installation still running".into()) },
        Err(e) => { if e.starts_with("installation interrupted") { log("STAGE_INTERRUPTED reboot_allowed=0"); } Err(e) }
    }
}
fn stage(name: &str, current: &str) -> Result<(), String> {
    if !bundle_name(name) { return Err("invalid bundle name".into()); }
    // Serialize request publication separately from the worker's long-lived lock.
    // Publish pending before launch: a failed launch must never expose old ready.
    let request_lock = fs::OpenOptions::new().create(true).write(true).mode(0o600)
        .custom_flags(NO_FOLLOW).open("/state/update-request.lock").map_err(|_| "request lock unavailable")?;
    if unsafe { flock(request_lock.as_raw_fd(), 2 | 4) } != 0 { return Err("update already starting".into()); }
    if worker_active()? || !rauc_idle()? { return Err("update already running".into()); }
    let id = fs::read_to_string("/proc/sys/kernel/random/uuid").map_err(|_| "request ID unavailable")?
        .trim().replace('-', "");
    if !request_id(&id) { return Err("invalid generated request ID".into()); }
    receipt_write(&id, current, "pending")?;
    command("/usr/bin/systemd-run", &["--unit=zuno-update-install", "--collect", "--service-type=exec",
        "--property=MemoryHigh=32M", "--property=MemoryMax=64M", "--property=TasksMax=16", "--property=KillMode=control-group", "--property=TimeoutStopSec=10s",
        "--property=StandardOutput=journal+console", "--property=StandardError=journal+console",
        "--", "/usr/lib/zunoos/zuno-update", "install-worker", name, &id])?;
    drop(request_lock);
    log(&format!("STAGE_BEGIN active={current} bundle={name}"));
    let start = Instant::now();
    while start.elapsed() < Duration::from_secs(180) {
        if let Some(s)=observe_request(Some(&id),current,read_receipt,worker_active)? {
            return terminal_receipt(&s,current);
        }
        std::thread::sleep(Duration::from_millis(500));
    }
    log("STAGE_PENDING reboot_allowed=0");
    Err("pending: installation still running; use stage-status".into())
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
            Some("install-worker") => install_worker(
                &std::env::args().nth(2).ok_or("bundle name required")?, &current,
                &std::env::args().nth(3).ok_or("request ID required")?),
            Some("stage-status") => stage_status(&current),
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
        if std::env::args().nth(1).as_deref() == Some("install-worker") { idle(); }
        eprintln!("ZUNO_M9 ERROR {e}");
        std::process::exit(if e.starts_with("pending:") { 75 } else { 1 });
    }
}
#[cfg(test)]
mod tests {
    #[test]
    fn worker_query_fails_closed() {
        assert_eq!(super::unit_active(false,"LoadState=not-found\nActiveState=inactive\n"),Ok(false));
        assert_eq!(super::unit_active(true,"LoadState=not-found\nActiveState=inactive\n"),Ok(false));
        assert_eq!(super::unit_active(true,"ActiveState=active\nLoadState=loaded\n"),Ok(true));
        assert_eq!(super::unit_active(true,"LoadState=loaded\nActiveState=inactive\n"),Ok(false));
        for (ok,s) in [(false,""),(false,"LoadState=loaded\nActiveState=inactive\n"),(true,"LoadState=error\nActiveState=inactive\n"),(true,"LoadState=loaded\nActiveState=inactive\nActiveState=active\n")] { assert!(super::unit_active(ok,s).is_err()); }
    }

    #[test]
    fn receipts_reject_ambiguous_or_untrusted_values() {
        let id = "0123456789abcdef0123456789abcdef";
        for state in ["pending", "ready", "failed"] {
            assert_eq!(super::receipt_parse(&format!("{id} A {state}\n")), Some((id,"A",state)));
        }
        for bad in ["", "a A ready", "0123456789abcdef0123456789abcdef C ready", "0123456789abcdef0123456789abcdef A ready extra", "0123456789abcdef0123456789abcdef A success"] {
            assert!(super::receipt_parse(bad).is_none());
        }
        assert!(!super::request_id("../../etc/shadow"));
    }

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
    fn boot_state_is_read_strictly() {
        let env = "# GRUB Environment Block\nORDER=B A\nA_OK=1\nA_TRY=0\nB_OK=0\nB_TRY=1\nSTATE_SCHEMA=1\n";
        assert_eq!(boot_state(env, "A"), Some((false, true, false)));
        assert_eq!(boot_state(env, "B"), Some((true, false, true)));
        assert_eq!(boot_state(env, "C"), None);
        for (from, to) in [("ORDER=B A", "ORDER=B"), ("B_OK=0", "B_OK=2"), ("B_OK=0\n", ""), ("B_OK=0", "B_OK=0\nB_OK=1"), ("ORDER=B A", "XORDER=B A")] {
            assert_eq!(boot_state(&env.replace(from, to), "B"), None, "{to}");
        }
    }
    #[test]
    fn target_is_never_the_running_slot() {
        assert_eq!(other("A"), Ok("B"));
        assert_eq!(other("B"), Ok("A"));
        assert!(other("").is_err());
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

#[cfg(test)]
mod completion_race_tests {
    use super::*;
    use std::cell::RefCell;
    const ID:&str="0123456789abcdef0123456789abcdef";
    const OTHER:&str="fedcba9876543210fedcba9876543210";
    fn line(id:&str,slot:&str,state:&str)->String { format!("{id} {slot} {state}\n") }
    #[test]
    fn worker_completion_between_receipt_read_and_inactivity_is_accepted() {
        let receipt=RefCell::new(line(ID,"A","pending"));
        let got=observe_request(Some(ID),"A",||Ok(receipt.borrow().clone()),||{
            *receipt.borrow_mut()=line(ID,"A","ready");Ok(false)
        });
        assert_eq!(got,Ok(Some(line(ID,"A","ready"))));
    }
    #[test]
    fn live_worker_never_exposes_ready() {
        assert_eq!(observe_request(Some(ID),"A",||Ok(line(ID,"A","ready")),||Ok(true)),Ok(None));
    }
    #[test]
    fn stopped_pending_is_not_success() {
        assert!(observe_request(Some(ID),"A",||Ok(line(ID,"A","pending")),||Ok(false)).is_err());
    }
    #[test]
    fn changed_request_or_slot_is_refused() {
        for next in [line(OTHER,"A","ready"),line(ID,"B","ready")] {
            let mut reads=0;
            assert!(observe_request(Some(ID),"A",||{reads+=1;Ok(if reads==1 {line(ID,"A","pending")} else {next.clone()})},||Ok(false)).is_err());
        }
        assert!(observe_request(Some(OTHER),"A",||Ok(line(ID,"A","ready")),||Ok(false)).is_err());
        assert!(observe_request(None,"B",||Ok(line(ID,"A","ready")),||Ok(false)).is_err());
    }
    #[test]
    fn worker_query_error_fails_closed() {
        assert!(observe_request(Some(ID),"A",||Ok(line(ID,"A","ready")),||Err("timeout".into())).is_err());
    }
    #[test]
    fn final_read_failure_cannot_reuse_old_ready() {
        let mut n=0;
        assert!(observe_request(Some(ID),"A",||{n+=1;if n==1 {Ok(line(ID,"A","ready"))} else {Err("I/O".into())}},||Ok(false)).is_err());
    }
    #[test]
    fn stable_failed_receipt_remains_failed() {
        let got=observe_request(Some(ID),"A",||Ok(line(ID,"A","failed")),||Ok(false)).unwrap().unwrap();
        assert_eq!(receipt_parse(&got),Some((ID,"A","failed")));
    }
    #[test]
    fn stable_matching_ready_is_accepted() {
        assert_eq!(observe_request(Some(ID),"A",||Ok(line(ID,"A","ready")),||Ok(false)),Ok(Some(line(ID,"A","ready"))));
    }
}

#[cfg(test)]
mod staging_tests {
    use super::*;

    #[test]
    fn copies_multiple_sync_intervals_and_rejects_size_changes() {
        let dir = std::env::temp_dir().join(format!("zuno-stage-{}", std::process::id()));
        fs::create_dir(&dir).unwrap();
        let contents = vec![0x5a; 4 * 1024 * 1024 + 3];
        fs::write(dir.join("source"), &contents).unwrap();
        let size = contents.len() as u64;
        for expected in [size, size - 1, size + 1] {
            let mut input = fs::File::open(dir.join("source")).unwrap();
            let mut output = fs::File::create(dir.join("dest")).unwrap();
            let result = stage_bundle(&mut input, &mut output, expected);
            if expected == size {
                assert_eq!(result, Ok(size));
                assert_eq!(fs::read(dir.join("dest")).unwrap(), contents);
            } else {
                assert!(result.is_err());
            }
        }
        fs::remove_dir_all(dir).unwrap();
    }
}
