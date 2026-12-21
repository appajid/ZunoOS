// Only the active desktop may request one of two fixed offline package actions.
use super::{command, unit_busy, zip_busy};
use std::path::Path;

fn state(active: bool, removed: bool, stored: bool) -> &'static str {
    if removed {
        "removed"
    } else if active {
        "active"
    } else if stored && Path::new("/run/zuno-fex/imported").is_file() {
        "staged"
    } else if stored {
        "repair"
    } else {
        "absent"
    }
}

fn current() -> &'static str {
    state(
        Path::new("/run/zuno-fex/ready").is_file(),
        Path::new("/run/zuno-fex/removed").is_file(),
        Path::new("/state/zuno-runtime/fex-wine.squashfs").is_file(),
    )
}

fn unit(status: &str, task: &str) -> Option<&'static str> {
    match (status, task) {
        ("absent" | "repair", "install") => Some("zuno-fex-manage@install.service"),
        ("active", "remove") => Some("zuno-fex-manage@remove.service"),
        _ => None,
    }
}

pub fn busy() -> Result<bool, String> {
    Ok(unit_busy("zuno-fex-manage@install.service")?
        || unit_busy("zuno-fex-manage@remove.service")?)
}
pub fn manage(task: &str) -> Result<String, String> {
    if !cfg!(target_arch = "aarch64") || !Path::new("/usr/lib/zunoos/fex-manage").is_file() {
        return Err("Windows support management unavailable".into());
    }
    if busy()? {
        return Err("A change is in progress. Refresh in a moment.".into());
    }
    let before = current();
    if task == "status" {
        return Ok(before.into());
    }
    let target = unit(before, task).ok_or("Status changed. Refresh and try again.")?;
    if super::fex_editor::busy()? { return Err("Close Notepad++ before changing Windows support.".into()); }
    for op in [
        "guided",
        "install",
        "launch",
        "uninstall",
        "remove-keep",
        "remove-delete",
    ] {
        if zip_busy(op)? {
            return Err("Close Windows apps and wait for pending tasks.".into());
        }
    }
    let done = command("/usr/bin/systemctl", &["start", target]);
    let after = current();
    if done.is_ok() && matches!((task, after), ("install", "staged") | ("remove", "removed")) {
        Ok(after.into())
    } else if task == "install" {
        Err("Check the Windows support media and free space, then retry.".into())
    } else {
        Err("Removal incomplete. Refresh to check status.".into())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn only_expected_transitions() {
        for status in ["active", "absent", "repair", "staged", "removed"] {
            for action in [
                "install",
                "remove",
                "delete",
                "../install",
                "install.service",
                "",
            ] {
                assert_eq!(
                    unit(status, action).is_some(),
                    matches!(
                        (status, action),
                        ("active", "remove") | ("absent" | "repair", "install")
                    )
                );
            }
        }
    }
    #[test]
    fn removal_takes_precedence() {
        assert_eq!(state(false, true, false), "removed");
        assert_eq!(state(true, false, true), "active");
        assert_eq!(state(false, false, false), "absent");
    }
}
