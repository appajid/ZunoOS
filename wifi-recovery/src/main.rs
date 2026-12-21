//! On-demand sleep snapshot and bounded resume recovery. No credentials are logged.
use std::{
    fs::{self, File, OpenOptions},
    io::Write,
    os::{
        fd::AsRawFd,
        unix::fs::{MetadataExt, OpenOptionsExt},
    },
    path::Path,
    process::{Command, Stdio},
    time::Duration,
};
const DIR: &str = "/run/zuno-controls";
unsafe extern "C" {
    fn geteuid() -> u32;
    fn flock(fd: i32, op: i32) -> i32;
}
fn cmd(path: &str, args: &[&str]) -> Result<String, String> {
    let o = Command::new("/usr/bin/timeout")
        .args(["8", path])
        .args(args)
        .env("LC_ALL", "C")
        .stdin(Stdio::null())
        .output()
        .map_err(|_| "command unavailable")?;
    if o.status.success() {
        Ok(String::from_utf8_lossy(&o.stdout)
            .chars()
            .take(4096)
            .collect())
    } else {
        Err("command failed".into())
    }
}
fn trusted(name: &str) -> Result<String, String> {
    let f = OpenOptions::new()
        .read(true)
        .custom_flags(0x20000)
        .open(format!("{DIR}/{name}"))
        .map_err(|_| "state unavailable")?;
    let m = f.metadata().map_err(|_| "state unavailable")?;
    if !m.is_file() || m.uid() != 0 || m.mode() & 0o022 != 0 || m.len() > 2048 {
        return Err("untrusted state".into());
    }
    use std::io::Read;
    let mut s = String::new();
    f.take(2049)
        .read_to_string(&mut s)
        .map_err(|_| "invalid state")?;
    Ok(s)
}
fn put(name: &str, s: &str) -> Result<(), String> {
    let temp = format!("{DIR}/.{name}.{}.tmp", std::process::id());
    let mut f = OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(0o600)
        .custom_flags(0x20000)
        .open(&temp)
        .map_err(|_| "state write failed")?;
    f.write_all(s.as_bytes())
        .map_err(|_| "state write failed")?;
    f.sync_data().map_err(|_| "state sync failed")?;
    fs::rename(&temp, format!("{DIR}/{name}")).map_err(|_| "state publish failed".into())
}
fn lock() -> Result<File, String> {
    let f = OpenOptions::new()
        .create(true)
        .read(true)
        .write(true)
        .mode(0o600)
        .custom_flags(0x20000)
        .open(format!("{DIR}/wifi.lock"))
        .map_err(|_| "lock unavailable")?;
    let m = f.metadata().map_err(|_| "lock unavailable")?;
    if m.uid() != 0 || m.mode() & 0o022 != 0 || !m.is_file() {
        return Err("untrusted lock".into());
    }
    if unsafe { flock(f.as_raw_fd(), 2) } != 0 {
        return Err("lock failed".into());
    }
    Ok(f)
}
fn iface(s: &str) -> bool {
    !s.is_empty()
        && s.len() <= 32
        && !s.starts_with('-')
        && s.bytes()
            .all(|c| c.is_ascii_alphanumeric() || b"_.:-".contains(&c))
}
fn uuid(s: &str) -> bool {
    s.len() == 36
        && s.bytes().enumerate().all(|(i, c)| {
            if [8, 13, 18, 23].contains(&i) {
                c == b'-'
            } else {
                c.is_ascii_hexdigit()
            }
        })
}
fn boot() -> String {
    fs::read_to_string("/proc/sys/kernel/random/boot_id")
        .unwrap_or_default()
        .trim()
        .into()
}
#[derive(Clone, Debug)]
struct Intent {
    connected: bool,
    iface: String,
    generation: String,
}
fn parse_intent(s: &str) -> Option<Intent> {
    let v = s.lines().collect::<Vec<_>>();
    if v.len() != 3
        || !["connected", "disconnected"].contains(&v[0])
        || !uuid(v[2])
        || (!v[1].is_empty() && !iface(v[1]))
    {
        return None;
    }
    Some(Intent {
        connected: v[0] == "connected",
        iface: v[1].into(),
        generation: v[2].into(),
    })
}
fn intent() -> Option<Intent> {
    parse_intent(&trusted("wifi.intent").ok()?).filter(|i| !i.connected || iface(&i.iface))
}
#[derive(Clone, Debug)]
struct Saved {
    boot: String,
    cycle: String,
    iface: String,
    generation: String,
    eligible: bool,
}
fn parse_saved(s: &str) -> Option<Saved> {
    let v = s.lines().collect::<Vec<_>>();
    if v.len() != 5
        || !uuid(v[0])
        || !uuid(v[1])
        || (!v[2].is_empty() && !iface(v[2]))
        || (!v[3].is_empty() && !uuid(v[3]))
        || !["0", "1"].contains(&v[4])
    {
        return None;
    }
    Some(Saved {
        boot: v[0].into(),
        cycle: v[1].into(),
        iface: v[2].into(),
        generation: v[3].into(),
        eligible: v[4] == "1",
    })
}
fn active() -> bool {
    cmd(
        "/usr/bin/systemctl",
        &["is-active", "--quiet", "zuno-wifi.service"],
    )
    .is_ok()
}
fn blocked(i: &str) -> bool {
    let phy = format!("/sys/class/net/{i}/phy80211");
    if let Ok(entries) = fs::read_dir(phy) {
        for e in entries.flatten() {
            if e.file_name().to_string_lossy().starts_with("rfkill") {
                for part in ["soft", "hard"] {
                    if fs::read_to_string(e.path().join(part)).is_ok_and(|s| s.trim() == "1") {
                        return true;
                    }
                }
            }
        }
    }
    false
}
fn healthy(i: &str) -> bool {
    fs::read_to_string(format!("/sys/class/net/{i}/carrier")).is_ok_and(|s| s.trim() == "1")
        && cmd(
            "/usr/sbin/ip",
            &["-4", "-o", "address", "show", "dev", i, "scope", "global"],
        )
        .is_ok_and(|s| s.contains(" inet "))
        && active()
}
fn eligible(i: &Intent) -> bool {
    i.connected
        && iface(&i.iface)
        && Path::new(&format!("/sys/class/net/{}/wireless", i.iface)).is_dir()
        && !blocked(&i.iface)
        && trusted("wifi.env").is_ok_and(|s| s.trim() == format!("ZUNO_WIFI_INTERFACE={}", i.iface))
        && trusted("wifi.conf").is_ok()
        && healthy(&i.iface)
}
#[derive(Debug, PartialEq)]
enum Decision {
    Offline,
    Stale,
    NewIntent,
    Blocked,
    Ready,
    Repair,
}
fn decision(
    s: &Saved,
    current: Option<&Intent>,
    same_boot: bool,
    radio_blocked: bool,
    ready: bool,
) -> Decision {
    if !same_boot {
        return Decision::Stale;
    }
    if !s.eligible {
        return Decision::Offline;
    }
    let Some(i) = current else {
        return Decision::NewIntent;
    };
    if !i.connected || i.iface != s.iface || i.generation != s.generation {
        return Decision::NewIntent;
    }
    if radio_blocked {
        return Decision::Blocked;
    }
    if ready {
        Decision::Ready
    } else {
        Decision::Repair
    }
}
fn evaluate(s: &Saved) -> Decision {
    decision(
        s,
        intent().as_ref(),
        s.boot == boot(),
        blocked(&s.iface),
        iface(&s.iface) && healthy(&s.iface),
    )
}
fn log(s: &str) {
    println!("ZUNO_WIFI_RECOVERY {s}");
}
fn prepare() -> Result<(), String> {
    let _l = lock()?;
    let i = intent();
    let ok = i.as_ref().is_some_and(eligible);
    let cycle =
        fs::read_to_string("/proc/sys/kernel/random/uuid").map_err(|_| "cycle unavailable")?;
    let s = Saved {
        boot: boot(),
        cycle: cycle.trim().into(),
        iface: i.as_ref().map(|x| x.iface.clone()).unwrap_or_default(),
        generation: i.as_ref().map(|x| x.generation.clone()).unwrap_or_default(),
        eligible: ok,
    };
    put(
        "wifi.sleep",
        &format!(
            "{}\n{}\n{}\n{}\n{}\n",
            s.boot,
            s.cycle,
            s.iface,
            s.generation,
            u8::from(ok)
        ),
    )?;
    log(&format!(
        "PREPARE cycle={} connected_before={}",
        s.cycle, ok
    ));
    Ok(())
}
fn preflight() -> Result<(), String> {
    let _l = lock()?;
    if cmd(
        "/usr/bin/systemctl",
        &["is-active", "--quiet", "zuno-resume.service"],
    )
    .is_ok()
    {
        return Err("Previous resume checks are still running".into());
    }
    if !intent().as_ref().is_some_and(eligible) {
        return Err("Wi-Fi is not connected before sleep. Connect in Network, verify a transfer with choice 3, then retry choice 5.".into());
    }
    log("PREFLIGHT_CONNECTED");
    Ok(())
}
fn recover() -> Result<(), String> {
    let s = parse_saved(&trusted("wifi.sleep")?).ok_or("invalid sleep snapshot")?;
    log(&format!("BEGIN cycle={}", s.cycle));
    for _ in 0..15 {
        let d = {
            let _l = lock()?;
            evaluate(&s)
        };
        if d != Decision::Repair {
            log(&format!("RESULT {:?}", d));
            return Ok(());
        }
        std::thread::sleep(Duration::from_secs(1));
    }
    {
        let _l = lock()?;
        let d = evaluate(&s);
        if d != Decision::Repair {
            log(&format!("RESULT {:?}", d));
            return Ok(());
        }
        // One bounded repair only; never unblock a radio or reset the driver/module.
        log("REPAIR_ATTEMPT count=1");
        let _ = cmd("/usr/bin/systemctl", &["reset-failed", "zuno-wifi.service"]);
        if cmd("/usr/sbin/ip", &["link", "set", "dev", &s.iface, "up"]).is_err()
            || cmd("/usr/bin/systemctl", &["restart", "zuno-wifi.service"]).is_err()
        {
            log("RESULT Failed command");
            return Ok(());
        }
        let _ = cmd("/usr/bin/networkctl", &["reconfigure", &s.iface]);
        let _ = cmd("/usr/bin/networkctl", &["renew", &s.iface]);
    }
    for _ in 0..20 {
        let d = {
            let _l = lock()?;
            evaluate(&s)
        };
        if d != Decision::Repair {
            log(&format!("RESULT {:?}", d));
            return Ok(());
        }
        std::thread::sleep(Duration::from_secs(1));
    }
    log("RESULT Failed link-or-address");
    Ok(())
}
// Diagnostic setup is transactional: do not destroy a working profile on failure.
fn valid_credentials(ssid: &str, secret: &str) -> bool {
    !ssid.is_empty()
        && ssid.len() <= 32
        && (8..=63).contains(&secret.len())
        && !ssid.chars().chain(secret.chars()).any(char::is_control)
}
fn matches_network(i: &str, ssid: &str) -> bool {
    healthy(i)
        && cmd("/usr/sbin/iw", &["dev", i, "link"])
            .is_ok_and(|s| s.lines().any(|l| l.strip_prefix("\tSSID: ") == Some(ssid)))
}
fn same_generation(g: &str) -> bool {
    intent().is_some_and(|i| i.connected && i.generation == g)
}
fn setup() -> Result<(), String> {
    use std::io::Read;
    let interface = std::env::args().nth(2).ok_or("Missing interface")?;
    if !iface(&interface) || !Path::new(&format!("/sys/class/net/{interface}/wireless")).is_dir() {
        return Err("Invalid wireless interface".into());
    }
    let mut input = String::new();
    std::io::stdin()
        .take(130)
        .read_to_string(&mut input)
        .map_err(|_| "Invalid credentials")?;
    let fields = input.lines().collect::<Vec<_>>();
    if fields.len() != 2 || !valid_credentials(fields[0], fields[1]) {
        return Err(
            "Use a 1-32 byte SSID and 8-63 byte WPA2 password; existing connection unchanged"
                .into(),
        );
    }
    let (ssid, secret) = (fields[0], fields[1]);
    let mut process = Command::new("/usr/bin/timeout")
        .args(["5", "/usr/bin/wpa_passphrase", ssid])
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::null())
        .spawn()
        .map_err(|_| "Configuration failed")?;
    process
        .stdin
        .take()
        .ok_or("Configuration failed")?
        .write_all(format!("{secret}\n").as_bytes())
        .map_err(|_| "Configuration failed")?;
    let output = process
        .wait_with_output()
        .map_err(|_| "Configuration failed")?;
    if !output.status.success() {
        return Err("Configuration failed; existing connection unchanged".into());
    }
    let config = String::from_utf8(output.stdout)
        .map_err(|_| "Configuration failed")?
        .lines()
        .filter(|l| !l.trim_start().starts_with("#psk="))
        .collect::<Vec<_>>()
        .join("\n");
    let generation = fs::read_to_string("/proc/sys/kernel/random/uuid")
        .map_err(|_| "Generation unavailable")?
        .trim()
        .to_string();
    let (previous, restore_running) = {
        let _l = lock()?;
        if cmd(
            "/usr/bin/systemctl",
            &["is-active", "--quiet", "zuno-resume.service"],
        )
        .is_ok()
        {
            return Err("Wait for resume checks before changing Wi-Fi".into());
        }
        let previous = ["wifi.conf", "wifi.env", "wifi.intent"].map(|name| trusted(name).ok());
        let restore_running = intent().as_ref().is_some_and(eligible);
        put("wifi.conf", &config)?;
        put("wifi.env", &format!("ZUNO_WIFI_INTERFACE={interface}\n"))?;
        put(
            "wifi.intent",
            &format!("connected\n{interface}\n{generation}\n"),
        )?;
        let _ = cmd("/usr/bin/systemctl", &["restart", "zuno-wifi.service"]);
        let _ = cmd("/usr/bin/networkctl", &["reconfigure", &interface]);
        (previous, restore_running)
    };
    for _ in 0..25 {
        {
            let _l = lock()?;
            if !same_generation(&generation) {
                log("WIFI_SETUP_SUPERSEDED");
                return Ok(());
            }
            if matches_network(&interface, ssid) {
                log("WIFI_SETUP_CONNECTED");
                return Ok(());
            }
        }
        std::thread::sleep(Duration::from_secs(1));
    }
    let restore_interface = {
        let _l = lock()?;
        if !same_generation(&generation) {
            log("WIFI_SETUP_SUPERSEDED");
            return Ok(());
        }
        for (name, value) in ["wifi.conf", "wifi.env", "wifi.intent"]
            .into_iter()
            .zip(previous.iter())
        {
            match value {
                Some(s) => put(name, s)?,
                None => {
                    let _ = fs::remove_file(format!("{DIR}/{name}"));
                }
            }
        }
        if restore_running {
            let i = intent().ok_or("Previous intent unavailable")?;
            let _ = cmd("/usr/bin/systemctl", &["restart", "zuno-wifi.service"]);
            let _ = cmd("/usr/bin/networkctl", &["reconfigure", &i.iface]);
            let _ = cmd("/usr/bin/networkctl", &["renew", &i.iface]);
            Some(i)
        } else {
            let _ = cmd("/usr/bin/systemctl", &["stop", "zuno-wifi.service"]);
            None
        }
    };
    if let Some(i) = restore_interface {
        for _ in 0..25 {
            {
                let _l = lock()?;
                if !same_generation(&i.generation) {
                    log("WIFI_SETUP_SUPERSEDED");
                    return Ok(());
                }
                if healthy(&i.iface) {
                    log("WIFI_SETUP_FAILED_PREVIOUS_RESTORED");
                    return Err("New connection failed; previous connection restored".into());
                }
            }
            std::thread::sleep(Duration::from_secs(1));
        }
        log("WIFI_SETUP_FAILED_PREVIOUS_NOT_READY");
    } else {
        log("WIFI_SETUP_FAILED_NO_PREVIOUS_CONNECTION");
    }
    Err("Connection failed; settings rolled back; inspect saved diagnostics".into())
}

fn run() -> Result<(), String> {
    if unsafe { geteuid() } != 0
        || fs::read_to_string("/etc/zunoos-m8-diagnostic")
            .unwrap_or_default()
            .trim()
            != "experimental-test-media-only"
    {
        return Err("Requires ZunoOS diagnostic environment".into());
    }
    match std::env::args().nth(1).as_deref() {
        Some("connect") => setup(),
        Some("prepare") => prepare(),
        Some("preflight") => preflight(),
        Some("recover") => recover(),
        Some("queue") => {
            cmd(
                "/usr/bin/systemctl",
                &["start", "--no-block", "zuno-resume.service"],
            )?;
            Ok(())
        }
        Some("complete") => {
            let s = parse_saved(&trusted("wifi.sleep")?).ok_or("invalid sleep snapshot")?;
            put("resume-complete", &format!("{}\n", s.cycle))?;
            log("RESUME_EVIDENCE_READY");
            Ok(())
        }
        _ => Err("Invalid operation".into()),
    }
}
fn main() {
    if let Err(e) = run() {
        eprintln!("ZUNO_WIFI_RECOVERY ERROR {e}");
        std::process::exit(1);
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    fn sample() -> (Saved, Intent) {
        (
            Saved {
                boot: "b".into(),
                cycle: "c".into(),
                iface: "wlan1".into(),
                generation: "g".into(),
                eligible: true,
            },
            Intent {
                connected: true,
                iface: "wlan1".into(),
                generation: "g".into(),
            },
        )
    }
    #[test]
    fn preserve_disconnect_and_new_profile() {
        let (s, mut i) = sample();
        i.connected = false;
        assert_eq!(
            decision(&s, Some(&i), true, false, false),
            Decision::NewIntent
        );
        i.connected = true;
        i.generation = "new".into();
        assert_eq!(
            decision(&s, Some(&i), true, false, false),
            Decision::NewIntent
        );
        assert_eq!(decision(&s, None, true, false, false), Decision::NewIntent);
    }
    #[test]
    fn only_repair_previously_connected() {
        let (mut s, i) = sample();
        assert_eq!(decision(&s, Some(&i), true, false, false), Decision::Repair);
        s.eligible = false;
        assert_eq!(
            decision(&s, Some(&i), true, false, false),
            Decision::Offline
        );
    }
    #[test]
    fn preserve_radio_and_healthy_link() {
        let (s, i) = sample();
        assert_eq!(decision(&s, Some(&i), true, true, false), Decision::Blocked);
        assert_eq!(decision(&s, Some(&i), true, false, true), Decision::Ready);
        assert_eq!(decision(&s, Some(&i), false, false, false), Decision::Stale);
    }
    #[test]
    fn reject_state_injection() {
        for i in ["../wlan", "-x", "wlan0\nfoo", "", "wlan 0"] {
            assert!(!iface(i));
        }
        assert!(parse_intent("connected\nwlan1\nnot-a-generation\n").is_none());
        assert!(parse_saved("garbage").is_none());
        assert!(iface("wlp3s0"));
    }
}

#[cfg(test)]
mod setup_tests {
    use super::*;
    #[test]
    fn credentials_reject_empty_control_and_out_of_bounds() {
        for (ssid, secret) in [
            ("", "12345678"),
            ("a", "short"),
            ("a\nb", "12345678"),
            ("a", "1234567\t"),
        ] {
            assert!(!valid_credentials(ssid, secret));
        }
        assert!(!valid_credentials(&"a".repeat(33), "12345678"));
        assert!(!valid_credentials("a", &"p".repeat(64)));
        assert!(valid_credentials(" a ", "12345678"));
    }
}
