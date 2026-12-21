//! losetup may finish before devtmpfs has published the partition nodes.
use std::os::unix::{fs::OpenOptionsExt, io::AsRawFd};
use std::path::Path;
use std::{
    fs::{self, File},
    io::{self, ErrorKind},
    os::unix::fs::{FileExt, FileTypeExt, MetadataExt},
    process::Command,
    time::Duration,
};

const POLLS: usize = 80;

fn wait_for<T>(
    mut probe: impl FnMut() -> io::Result<T>,
    mut pause: impl FnMut(),
) -> Result<(T, usize), String> {
    for attempt in 0..=POLLS {
        match probe() {
            Ok(value) => return Ok((value, attempt)),
            Err(e) if e.kind() == ErrorKind::NotFound || e.raw_os_error() == Some(6) => {
                // ENOENT or ENXIO while the kernel makes the partition available.
                if attempt == POLLS {
                    break;
                }
                pause();
            }
            Err(e) => return Err(format!("boot partition probe: {e}")),
        }
    }
    Err("boot partition unavailable after 80 waits".into())
}

fn node(loop_name: &str) -> io::Result<File> {
    let part = format!("{loop_name}p3");
    let path = format!("/dev/{part}");
    let meta = fs::symlink_metadata(&path)?;
    if !meta.file_type().is_block_device() {
        return Err(io::Error::other("expected a loop block partition"));
    }
    // Match devtmpfs to this loop's kernel partition, including extended minors.
    let dev = meta.rdev();
    let major = (dev >> 8) & 0xfff;
    let minor = (dev & 255) | ((dev >> 12) & 0xfff00);
    let id = fs::read_to_string(format!("/sys/class/block/{loop_name}/{part}/dev"))?;
    if id.trim() != format!("{major}:{minor}") {
        return Err(io::Error::other("boot partition device mismatch"));
    }
    let f = File::open(path)?;
    if f.metadata()?.rdev() != dev {
        return Err(io::Error::other("boot partition changed"));
    }
    Ok(f)
}

// The ZUNOBOOT ext superblock starts at byte 1024. Read only the fields we need.
fn boot_id(f: &File, offset: u64) -> Result<[u8; 16], String> {
    let mut sb = [0u8; 136];
    f.read_exact_at(&mut sb, offset + 1024)
        .map_err(|e| format!("boot superblock read: {e}"))?;
    if sb[56..58] != [0x53, 0xef] || &sb[120..129] != b"ZUNOBOOT\0" {
        return Err("unexpected boot filesystem".into());
    }
    Ok(sb[104..120].try_into().unwrap())
}

fn verify(old: [u8; 16], new: [u8; 16]) -> Result<(), String> {
    if old == new || new == [0; 16] {
        return Err("boot UUID readback failed".into());
    }
    Ok(())
}

pub fn ready(device: &str, expected: [u8; 16]) -> Result<(), String> {
    let name = device.strip_prefix("/dev/").ok_or("invalid loop path")?;
    let digits = name.strip_prefix("loop").ok_or("invalid loop device")?;
    if digits.is_empty() || !digits.bytes().all(|c| c.is_ascii_digit()) {
        return Err("invalid loop number".into());
    }
    let (file, waits) = wait_for(
        || node(name),
        || std::thread::sleep(Duration::from_millis(25)),
    )?;
    if boot_id(&file, 0)? != expected {
        return Err("attached boot UUID mismatch".into());
    }
    println!("M12_BOOT_UUID_VERIFIED waits={waits}");
    Ok(())
}

const START: u64 = 130 << 20;
pub const SIZE: u64 = 64 << 20;
fn geometry(entry: &[u8; 128]) -> Result<(), String> {
    let first = u64::from_le_bytes(entry[32..40].try_into().unwrap());
    let last = u64::from_le_bytes(entry[40..48].try_into().unwrap());
    let label: Vec<u8> = "ZUNOBOOT"
        .encode_utf16()
        .flat_map(u16::to_le_bytes)
        .collect();
    if first != START / 512
        || last != (START + SIZE) / 512 - 1
        || entry[56..72] != label
        || entry[72..74] != [0, 0]
    {
        return Err("unexpected boot partition geometry".into());
    }
    Ok(())
}

// Stage only partition 3, before attaching the image. No global temporary name,
// RAM disk or second UUID write if the filesystem utility returns an error.
pub fn stage(disk: &File, parent: &Path) -> Result<[u8; 16], String> {
    let mut entry = [0; 128];
    disk.read_exact_at(&mut entry, 1024 + 2 * 128)
        .map_err(|_| "boot entry read")?;
    geometry(&entry)?;
    let old = boot_id(disk, START)?;
    // Linux O_TMPFILE includes O_DIRECTORY, whose value is architecture-specific.
    let directory = if cfg!(target_arch = "aarch64") {
        0x4000
    } else {
        0x10000
    };
    let tmp = fs::OpenOptions::new()
        .read(true)
        .write(true)
        .mode(0o600)
        .custom_flags(0x400000 | directory)
        .open(parent)
        .map_err(|e| format!("private boot staging: {e}"))?;
    tmp.set_len(SIZE).map_err(|_| "boot staging allocation")?;
    let mut buf = vec![0; 128 * 1024];
    for pos in (0..SIZE).step_by(buf.len()) {
        disk.read_exact_at(&mut buf, START + pos)
            .map_err(|_| "boot copy read")?;
        if buf.iter().any(|&v| v != 0) {
            tmp.write_all_at(&buf, pos)
                .map_err(|_| "boot staging write")?;
        }
    }
    let path = format!("/proc/{}/fd/{}", std::process::id(), tmp.as_raw_fd());
    let result = Command::new("/usr/sbin/tune2fs")
        .args(["-U", "random", &path])
        .env_clear()
        .env("PATH", "/usr/sbin:/usr/bin:/sbin:/bin")
        .env("LC_ALL", "C")
        .output()
        .map_err(|e| format!("cannot execute tune2fs: {e}"))?;
    if !result.status.success() {
        let msg = String::from_utf8_lossy(&result.stderr);
        let detail: String = msg.chars().filter(|c| !c.is_control()).take(240).collect();
        return Err(format!(
            "staged tune2fs failed ({}): {detail}",
            result.status
        ));
    }
    let new = boot_id(&tmp, 0)?;
    verify(old, new)?;
    if tmp.metadata().map_err(|_| "boot staging metadata")?.len() != SIZE {
        return Err("boot size changed".into());
    }
    let mut prev = vec![0; buf.len()];
    for pos in (0..SIZE).step_by(buf.len()) {
        tmp.read_exact_at(&mut buf, pos)
            .map_err(|_| "boot staging readback")?;
        disk.read_exact_at(&mut prev, START + pos)
            .map_err(|_| "boot comparison")?;
        if buf != prev {
            disk.write_all_at(&buf, START + pos)
                .map_err(|_| "boot update")?
        }
    }
    disk.sync_data().map_err(|_| "boot update flush")?;
    if boot_id(disk, START)? != new {
        return Err("boot copy mismatch".into());
    }
    println!("M12_BOOT_UUID_STAGED");
    Ok(new)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn ready_no_sleep() {
        assert_eq!(wait_for(|| Ok(1), || panic!()).unwrap(), (1, 0))
    }
    #[test]
    fn late_node() {
        let mut n = 0;
        let value = wait_for(
            || {
                n += 1;
                match n {
                    1 => Err(ErrorKind::NotFound.into()),
                    2 => Err(io::Error::from_raw_os_error(6)),
                    _ => Ok(7),
                }
            },
            || {},
        )
        .unwrap();
        assert_eq!(value, (7, 2));
    }
    #[test]
    fn timeout() {
        let mut waits = 0;
        assert!(wait_for::<()>(|| Err(ErrorKind::NotFound.into()), || waits += 1).is_err());
        assert_eq!(waits, POLLS);
    }
    #[test]
    fn permanent_error() {
        assert!(wait_for::<()>(|| Err(ErrorKind::PermissionDenied.into()), || panic!()).is_err());
    }
    #[test]
    fn reject_bad_path() {
        for path in ["", "/dev/loop", "/dev/vda", "/dev/loop0p1", "/dev/loop1/.."] {
            assert!(ready(path, [0; 16]).is_err())
        }
    }
    #[test]
    fn check_readback() {
        assert!(verify([1; 16], [1; 16]).is_err());
        assert!(verify([1; 16], [0; 16]).is_err());
        assert!(verify([1; 16], [2; 16]).is_ok());
    }

    #[test]
    fn guard_geometry() {
        let mut entry = [0u8; 128];
        entry[32..40].copy_from_slice(&(START / 512).to_le_bytes());
        entry[40..48].copy_from_slice(&((START + SIZE) / 512 - 1).to_le_bytes());
        for (i, b) in b"ZUNOBOOT".iter().enumerate() {
            entry[56 + 2 * i] = *b
        }
        assert!(geometry(&entry).is_ok());
        for i in [32, 40, 56, 72] {
            let mut bad = entry;
            bad[i] ^= 1;
            assert!(geometry(&bad).is_err())
        }
    }
}
