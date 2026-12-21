//! The desktop can choose only a plain bundle in the read-only QEMU update folder.
use super::{command, unit_busy};
use std::{fs, path::Path};

const INBOX: &str = "/state/inbox";

fn valid_name(name: &str) -> bool {
    name.len() <= 64 && name.starts_with(|c: char| c.is_ascii_alphanumeric())
        && name.ends_with(".raucb")
        && name.bytes().all(|c| c.is_ascii_alphanumeric() || b"._-".contains(&c))
}

fn available() -> Result<Vec<String>, String> {
    command("/usr/bin/systemctl", &["start", "state-inbox.mount"])
        .map_err(|_| "Attach the QEMU update folder and try again")?;
    let mounts = fs::read_to_string("/proc/mounts").map_err(|_| "Cannot check update folder")?;
    if !mounts.lines().any(|line| {
        let mut fields = line.split_whitespace();
        fields.next() == Some("zuno-updates") && fields.next() == Some(INBOX)
            && fields.next() == Some("9p") && fields.next().is_some_and(|s| s.split(',').any(|flag| flag == "ro"))
    }) { return Err("Read-only update folder required".into()); }

    let mut files = Vec::new();
    for entry in fs::read_dir(INBOX).map_err(|_| "Cannot read update folder")? {
        let entry = entry.map_err(|_| "Cannot inspect update folder")?;
        let name = entry.file_name();
        let Some(name) = name.to_str() else { continue };
        if valid_name(name) && entry.file_type().is_ok_and(|t| t.is_file()) {
            files.push(name.to_owned());
            if files.len() > 8 { return Err("Choose a folder with at most eight update bundles".into()); }
        }
    }
    files.sort();
    Ok(files)
}

pub fn list() -> Result<String,String> { Ok(available()?.join("\n")) }

pub fn stage(name: &str) -> Result<String,String> {
    if !valid_name(name) || !available()?.iter().any(|file| file == name) {
        return Err("Select an available update bundle".into());
    }
    let size = fs::symlink_metadata(Path::new(INBOX).join(name)).map_err(|_| "Bundle unavailable")?;
    if !size.is_file() || size.len() == 0 || size.len() > 512 * 1024 * 1024 {
        return Err("Update bundle size or type is unsupported".into());
    }
    if unit_busy("zuno-update-install.service")? ||
        !command("/usr/bin/systemctl",&["list-jobs","--no-legend","--plain","zuno-desktop-update@*.service"])?.trim().is_empty() {
        return Err("An update is already in progress".into());
    }
    command("/usr/bin/systemctl",&["start","--no-block",&format!("zuno-desktop-update@{name}.service")])?;
    Ok("Checking update".into())
}

pub fn progress(name: &str) -> Result<String,String> {
    if !valid_name(name) { return Err("Invalid update selection".into()); }
    let unit = format!("zuno-desktop-update@{name}.service");
    if unit_busy(&unit)? || unit_busy("zuno-update-install.service")? { return Ok("Working".into()); }
    if command("/usr/bin/systemctl",&["show","--property=Result","--value",&unit])?.trim() != "success" {
        return Err("Update refused or failed. Keep using the current slot.".into());
    }
    let result = command("/usr/lib/zunoos/zuno-update",&["stage-status"])?;
    if result.contains("STAGE_COMPLETE inactive_ready=1 reboot_required=1") { Ok("Ready".into()) }
    else { Err("Update completion could not be verified".into()) }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn restrict_bundle_and_unit_instance_names() {
        assert!(valid_name("managed-alpha-update.raucb"));
        for name in ["../x.raucb", ".x.raucb", "x@y.raucb", "-x.raucb", "a/b.raucb", "x.service", "x%I.raucb"] {
            assert!(!valid_name(name));
        }
    }
}
