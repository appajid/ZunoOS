//! QEMU test utility only. Operate exclusively on the dedicated scratch image.
#[path = "../src/boot_uuid.rs"]
mod boot_uuid;
use std::{fs, process::Command};
fn main() {
    let file = "/work/uuid-test.img";
    assert!(fs::symlink_metadata(file).unwrap().file_type().is_file());
    let disk = fs::OpenOptions::new()
        .read(true)
        .write(true)
        .open(file)
        .unwrap();
    for i in 1..=32 {
        let new_id = boot_uuid::stage(&disk, std::path::Path::new("/work")).unwrap();
        let out = Command::new("/usr/sbin/losetup")
            .args(["--find", "--show", "--partscan", file])
            .output()
            .unwrap();
        assert!(out.status.success());
        let dev = std::str::from_utf8(&out.stdout).unwrap().trim();
        let result = boot_uuid::ready(dev, new_id);
        assert!(Command::new("/usr/sbin/losetup")
            .args(["-d", dev])
            .status()
            .unwrap()
            .success());
        result.unwrap();
        println!("UUID_TEST_OK {i}");
    }
}
