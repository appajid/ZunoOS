// ARM64 editor requests have fixed service names. No caller-supplied path reaches systemd.
use super::{command, unit_busy, windows_available, windows_runtime};
use std::path::Path;

const SETUP: &str = "zuno-npp@guided.service";
const OPEN: &str = "zuno-npp@launch.service";
const KEEP: &str = "zuno-npp@remove-keep.service";
const DELETE: &str = "zuno-npp@remove-delete.service";
const PREFIX: &str = "/state/zuno-windows/npp-prefix";
pub fn installed() -> bool {
    cfg!(target_arch="aarch64") && windows_available("launch")
        && Path::new("/state/zuno-windows/npp-prefix/drive_c/editor/notepad++.exe").is_file()
}
pub fn busy() -> Result<bool,String> {
    Ok(unit_busy(SETUP)? || unit_busy(OPEN)? || unit_busy(KEEP)? || unit_busy(DELETE)?)
}
pub fn state() -> Result<String,String> {
    Ok(if unit_busy(SETUP)? {"Installing"} else if installed() {"Installed"} else {"Incomplete"}.into())
}
fn service(task:&str) -> Result<&'static str,String> {
    match task {
        "remove-keep" => Ok(KEEP),
        "remove-delete" => Ok(DELETE),
        "guided" => Ok(SETUP),
        "launch" | "stop" => Ok(OPEN),
        _ => Err("Unsupported editor action".into()),
    }
}
pub fn removal_state(task:&str) -> Result<String,String> {
    let unit=service(task)?;
    if unit!=KEEP && unit!=DELETE {return Err("Invalid removal choice".into());}
    if unit_busy(unit)? {return Ok("Removing".into());}
    let result=command("/usr/bin/systemctl",&["show","--property=Result","--value",unit])?;
    let prefix=Path::new(PREFIX);
    if result.trim()!="success" || prefix.join("drive_c/editor/notepad++.exe").try_exists().unwrap_or(true)
        || prefix.try_exists().ok()!=Some(unit==KEEP) {
        return Err("Notepad++ removal incomplete. Refresh Apps.".into());
    }
    Ok("Removed".into())
}
pub fn action(task:&str) -> Result<String,String> {
    let unit=service(task)?;
    if task=="stop" {return command("/usr/bin/systemctl",&["stop",unit]);}
    if !windows_available("launch") || windows_runtime::busy()? {
        return Err("Enable Windows support in Settings first".into());
    }
    if busy()? {return Err("Close Notepad++ or wait for setup".into());}
    if unit!=SETUP && !installed() {return Err("Install Notepad++ from Files first".into());}
    if task=="guided" && installed() {return Err("Notepad++ already installed".into());}
    command("/usr/bin/systemctl",&["start","--no-block",unit])?;
    Ok("Request started".into())
}
#[test]
fn fixed_editor_units() {
    assert_eq!(service("guided").unwrap(),SETUP);
    assert_eq!(service("launch").unwrap(),OPEN);
    assert_eq!(service("remove-keep").unwrap(),KEEP);
    assert_eq!(service("remove-delete").unwrap(),DELETE);
    assert!(removal_state("launch").is_err());
    for task in ["remove-keep/../remove-delete", "remove-delete extra", "", "install", "remove", "../launch", "launch.service"] {
        assert!(service(task).is_err());
    }
}
