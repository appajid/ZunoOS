use std::{
    env, fs,
    path::Path,
    process::{self, Command},
    thread,
    time::{Duration, Instant},
};

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum Architecture {
    X86_64,
    Arm64,
}

impl Architecture {
    fn parse(value: &str) -> Result<Self, String> {
        match value {
            "x86-64" | "x86_64" | "amd64" => Ok(Self::X86_64),
            "arm64" | "aarch64" => Ok(Self::Arm64),
            _ => Err(format!("unsupported architecture: {value}")),
        }
    }
    fn debian(self) -> &'static str {
        match self {
            Self::X86_64 => "amd64",
            Self::Arm64 => "arm64",
        }
    }
    fn qemu(self) -> &'static str {
        match self {
            Self::X86_64 => "qemu-system-x86_64",
            Self::Arm64 => "qemu-system-aarch64",
        }
    }
    fn console(self) -> &'static str {
        match self {
            Self::X86_64 => "ttyS0",
            Self::Arm64 => "ttyAMA0",
        }
    }
    fn kernel_package(self) -> &'static str {
        match self {
            Self::X86_64 => "linux-image-amd64",
            Self::Arm64 => "linux-image-arm64",
        }
    }
    fn rust_target(self) -> &'static str {
        match self {
            Self::X86_64 => "x86_64-unknown-linux-gnu",
            Self::Arm64 => "aarch64-unknown-linux-gnu",
        }
    }
}

fn verify_artifacts(dir: &Path) -> Result<(), String> {
    // The Linux build emits exactly these artifacts. Do not accept mere paths or empty files.
    for name in [
        "vmlinuz",
        "initrd.img",
        "rootfs.ext4",
        "packages.tsv",
        "build.env",
        "SHA256SUMS",
    ] {
        let path = dir.join(name);
        let m = fs::symlink_metadata(&path).map_err(|e| format!("{}: {e}", path.display()))?;
        if !m.file_type().is_file() || m.len() == 0 {
            return Err(format!("invalid artifact: {}", path.display()));
        }
    }
    let sums = fs::read_to_string(dir.join("SHA256SUMS")).map_err(|e| e.to_string())?;
    let expected = [
        "vmlinuz",
        "initrd.img",
        "rootfs.ext4",
        "packages.tsv",
        "build.env",
    ];
    let mut seen = Vec::new();
    for line in sums.lines() {
        let (hash, name) = line.split_once("  ").ok_or("invalid checksum line")?;
        if hash.len() != 64
            || !hash.bytes().all(|b| b.is_ascii_hexdigit())
            || !expected.contains(&name)
            || seen.contains(&name)
        {
            return Err("invalid or duplicate checksum entry".into());
        }
        seen.push(name);
    }
    if seen.len() != expected.len() {
        return Err("incomplete checksum manifest".into());
    }
    let status = Command::new("shasum")
        .args(["-a", "256", "-c", "SHA256SUMS"])
        .current_dir(dir)
        .status()
        .map_err(|e| e.to_string())?;
    if !status.success() {
        return Err("artifact checksum verification failed".into());
    }
    Ok(())
}

fn boot(arch: Architecture, dir: &Path, log: &Path) -> Result<(), String> {
    verify_artifacts(dir)?;
    // Refuse to overwrite existing evidence or follow a pre-existing symlink.
    let output = fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(log)
        .map_err(|e| e.to_string())?;
    let mut command = Command::new(arch.qemu());
    command.args([
        "-accel",
        "tcg",
        "-smp",
        "2",
        "-m",
        "1024",
        "-display",
        "none",
        "-monitor",
        "none",
        "-serial",
        "stdio",
        "-nic",
        "none",
        "-no-reboot",
        "-snapshot",
    ]);
    match arch {
        Architecture::Arm64 => {
            command.args(["-machine", "virt", "-cpu", "cortex-a72"]);
        }
        Architecture::X86_64 => {
            command.args(["-machine", "q35", "-cpu", "max"]);
        }
    }
    // Use explicit block device arguments, so paths containing commas are not interpreted as QEMU options.
    let image = dir
        .join("rootfs.ext4")
        .canonicalize()
        .map_err(|e| e.to_string())?;
    let image = image.to_str().ok_or("image path is not UTF-8")?;
    if image.contains(',') {
        return Err("QEMU image paths may not contain commas".into());
    }
    command
        .arg("-kernel")
        .arg(dir.join("vmlinuz"))
        .arg("-initrd")
        .arg(dir.join("initrd.img"));
    command.args([
        "-drive",
        &format!("file={image},format=raw,if=virtio"),
        "-append",
        &format!(
            "root=/dev/vda rw console={} loglevel=4 systemd.show_status=1",
            arch.console()
        ),
    ]);
    command
        .stdin(process::Stdio::null())
        .stdout(output.try_clone().map_err(|e| e.to_string())?)
        .stderr(output);
    let start = Instant::now();
    let mut child = command.spawn().map_err(|e| e.to_string())?;
    let mut ready_seconds = None;
    let result = loop {
        let bytes = match fs::read(log) {
            Ok(bytes) => bytes,
            Err(e) => break Err(e.to_string()),
        };
        let text = String::from_utf8_lossy(&bytes);
        if ready_seconds.is_none() && text.contains("ZUNOOS_READY") {
            ready_seconds = Some(start.elapsed().as_secs_f64());
        }
        if text.contains("ZUNOOS_BOOT_EVIDENCE_END") {
            break validate_boot_log(arch, &text);
        }
        if text.contains("Kernel panic") {
            break Err("kernel panic; inspect serial log".into());
        }
        match child.try_wait() {
            Ok(Some(status)) => break Err(format!("QEMU exited before boot evidence: {status}")),
            Err(e) => break Err(e.to_string()),
            Ok(None) => (),
        }
        if start.elapsed() > Duration::from_secs(180) {
            break Err("boot timeout after 180 seconds".into());
        }
        thread::sleep(Duration::from_millis(50));
    };
    let _ = child.kill();
    let _ = child.wait();
    result?;
    println!(
        "BOOT_VERIFIED arch={} ready_host_seconds={:.3} measurement_wall_seconds={:.3} log={}",
        arch.debian(),
        ready_seconds.ok_or("missing readiness marker")?,
        start.elapsed().as_secs_f64(),
        log.display()
    );
    Ok(())
}

fn validate_boot_log(arch: Architecture, text: &str) -> Result<(), String> {
    // journal+console adds a kernel timestamp and process prefix to each line.
    // Preserve the payload; otherwise the prefix on the end marker looks like a failed unit.
    if text.contains("Kernel panic") {
        return Err("kernel panic in serial log".into());
    }
    let journal_stream = text.lines().any(|line| line.contains("boot-evidence["));
    let normalized = text
        .lines()
        .filter(|line| !journal_stream || line.contains("boot-evidence["))
        .map(|line| line.split_once("]: ").map_or(line, |(_, payload)| payload))
        .collect::<Vec<_>>()
        .join("\n");
    let text = normalized.as_str();
    let machine = match arch {
        Architecture::X86_64 => "x86_64",
        Architecture::Arm64 => "aarch64",
    };
    if !text.contains(&format!("ZUNOOS_BOOT_OK arch={machine}")) || !text.contains("ID=zunoos") {
        return Err("boot identity or architecture mismatch".into());
    }
    if text.contains("Kernel panic") || text.contains("[FAILED]") || text.contains("[ FAILED ]") {
        return Err("boot log contains a kernel or service failure".into());
    }
    let units = text
        .split_once("ZUNOOS_SERVICES")
        .ok_or("missing failed-unit evidence")?
        .1;
    let units = units
        .split_once("ZUNOOS_BOOT_EVIDENCE_END")
        .ok_or("incomplete boot evidence")?
        .0;
    if !units.trim().is_empty() {
        return Err("failed systemd units or interleaved diagnostics; inspect serial log".into());
    }
    if !text.contains("MemTotal:") || !text.contains("MemAvailable:") {
        return Err("missing memory evidence".into());
    }
    Ok(())
}

fn run(args: &[String]) -> Result<(), String> {
    match args.first().map(String::as_str) {
        Some("plan") if args.len() == 2 => {
            let arch = Architecture::parse(&args[1])?;
            println!("ZunoOS console prototype\ndebian_arch={}\nrust_target={}\nkernel_package={}\nqemu={}\nconsole={}\nbuild_host=Debian Linux\nrelease_status=development only", arch.debian(), arch.rust_target(), arch.kernel_package(), arch.qemu(), arch.console());
        }
        Some("doctor") if args.len() == 1 => {
            println!("host={}-{}", env::consts::OS, env::consts::ARCH);
            let mut missing = false;
            for (tool, arg) in [
                ("rustc", "--version"),
                ("cargo", "--version"),
                ("cmake", "--version"),
                ("clang++", "--version"),
                ("shasum", "--version"),
                ("qemu-img", "--version"),
                ("qemu-system-x86_64", "--version"),
                ("qemu-system-aarch64", "--version"),
            ] {
                match Command::new(tool).arg(arg).output() {
                    Ok(out) if out.status.success() => println!(
                        "{tool}: {}",
                        String::from_utf8_lossy(&out.stdout)
                            .lines()
                            .next()
                            .unwrap_or("available")
                    ),
                    _ => {
                        eprintln!("MISSING: {tool}");
                        missing = true;
                    }
                }
            }
            if missing {
                return Err("host prerequisites incomplete".into());
            }
            println!("Host checks passed. Debian image construction still requires the documented Linux builder.");
        }
        Some("verify") if args.len() == 2 => verify_artifacts(Path::new(&args[1]))?,
        Some("boot") if args.len() == 4 => boot(Architecture::parse(&args[1])?, Path::new(&args[2]), Path::new(&args[3]))?,
        _ => {
            return Err(
                "usage: zuno doctor | zuno plan <x86-64|arm64> | zuno verify <artifact-directory> | zuno boot <architecture> <artifact-directory> <new-log-file>"
                    .into(),
            )
        }
    }
    Ok(())
}

fn main() {
    if let Err(e) = run(&env::args().skip(1).collect::<Vec<_>>()) {
        eprintln!("error: {e}");
        process::exit(1);
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::sync::atomic::{AtomicUsize, Ordering};
    static NEXT_FIXTURE: AtomicUsize = AtomicUsize::new(0);

    struct Fixture(std::path::PathBuf);
    impl Fixture {
        fn new() -> Self {
            let path = env::temp_dir().join(format!(
                "zuno-tests-{}-{}",
                process::id(),
                NEXT_FIXTURE.fetch_add(1, Ordering::Relaxed)
            ));
            fs::create_dir(&path).unwrap();
            // Test files are deliberately tiny; this is manifest validation, not an image boot test.
            for name in [
                "vmlinuz",
                "initrd.img",
                "rootfs.ext4",
                "packages.tsv",
                "build.env",
            ] {
                fs::write(path.join(name), b"zuno fixture\n").unwrap();
            }
            let hashes = Command::new("shasum")
                .args([
                    "-a",
                    "256",
                    "vmlinuz",
                    "initrd.img",
                    "rootfs.ext4",
                    "packages.tsv",
                    "build.env",
                ])
                .current_dir(&path)
                .output()
                .unwrap();
            assert!(hashes.status.success());
            fs::write(path.join("SHA256SUMS"), hashes.stdout).unwrap();
            Self(path)
        }
    }
    impl Drop for Fixture {
        fn drop(&mut self) {
            let _ = fs::remove_dir_all(&self.0);
        }
    }

    #[test]
    fn verify_rejects_tampering_and_incomplete_manifest() {
        let fixture = Fixture::new();
        assert!(verify_artifacts(&fixture.0).is_ok());
        fs::write(fixture.0.join("vmlinuz"), b"tampered kernel").unwrap();
        assert!(verify_artifacts(&fixture.0).is_err());
        let sums = fs::read_to_string(fixture.0.join("SHA256SUMS")).unwrap();
        fs::write(
            fixture.0.join("SHA256SUMS"),
            sums.lines().take(4).collect::<Vec<_>>().join("\n"),
        )
        .unwrap();
        assert!(verify_artifacts(&fixture.0).is_err());
    }

    #[test]
    fn verify_rejects_path_traversal_and_duplicate_entries() {
        let fixture = Fixture::new();
        let sums = fs::read_to_string(fixture.0.join("SHA256SUMS")).unwrap();
        fs::write(
            fixture.0.join("SHA256SUMS"),
            sums.replace("  vmlinuz", "  ../vmlinuz"),
        )
        .unwrap();
        assert!(verify_artifacts(&fixture.0).is_err());
        fs::write(
            fixture.0.join("SHA256SUMS"),
            format!("{sums}{}\n", sums.lines().next().unwrap()),
        )
        .unwrap();
        assert!(verify_artifacts(&fixture.0).is_err());
    }

    #[cfg(unix)]
    #[test]
    fn verify_rejects_symlinked_payload() {
        let fixture = Fixture::new();
        fs::remove_file(fixture.0.join("vmlinuz")).unwrap();
        std::os::unix::fs::symlink("initrd.img", fixture.0.join("vmlinuz")).unwrap();
        assert!(verify_artifacts(&fixture.0).is_err());
    }
    #[test]
    fn architecture_mapping() {
        assert_eq!(Architecture::parse("x86-64").unwrap().debian(), "amd64");
        assert_eq!(Architecture::parse("aarch64").unwrap().debian(), "arm64");
        assert_eq!(Architecture::parse("amd64").unwrap().console(), "ttyS0");
        assert_eq!(Architecture::parse("arm64").unwrap().console(), "ttyAMA0");
    }
    #[test]
    fn reject_unknown_architectures() {
        for s in ["", "i386", "arm", "../arm64", "arm64;reboot"] {
            assert!(Architecture::parse(s).is_err());
        }
    }
    #[test]
    fn missing_images_do_not_pass() {
        assert!(verify_artifacts(Path::new("/does-not-exist/zunoos")).is_err());
    }
    #[test]
    fn reject_extra_cli_arguments() {
        assert!(run(&["plan".into(), "arm64".into(), "unexpected".into()]).is_err());
    }

    #[test]
    fn boot_log_rejects_wrong_architecture_and_failed_units() {
        let good = "ZUNOOS_BOOT_OK arch=aarch64\nID=zunoos\nMemTotal: 1000 kB\nMemAvailable: 900 kB\nZUNOOS_SERVICES\nZUNOOS_BOOT_EVIDENCE_END\n";
        assert!(validate_boot_log(Architecture::Arm64, good).is_ok());
        let prefixed = good
            .lines()
            .map(|line| format!("[   14.900] boot-evidence[314]: {line}"))
            .collect::<Vec<_>>()
            .join("\n");
        assert!(validate_boot_log(Architecture::Arm64, &prefixed).is_ok());
        let interleaved = prefixed.replace(
            "ZUNOOS_SERVICES\n",
            "ZUNOOS_SERVICES\n[  OK  ] Started systemd-logind.service\n",
        );
        assert!(validate_boot_log(Architecture::Arm64, &interleaved).is_ok());
        let failed_prefixed = prefixed.replace("ZUNOOS_SERVICES\n", "ZUNOOS_SERVICES\n[   14.901] boot-evidence[320]: broken.service loaded failed failed\n");
        assert!(validate_boot_log(Architecture::Arm64, &failed_prefixed).is_err());
        assert!(validate_boot_log(Architecture::X86_64, good).is_err());
        assert!(validate_boot_log(
            Architecture::Arm64,
            &good.replace(
                "ZUNOOS_SERVICES\n",
                "ZUNOOS_SERVICES\nfailed.service loaded failed\n"
            )
        )
        .is_err());
        assert!(validate_boot_log(
            Architecture::Arm64,
            &good.replace("ZUNOOS_BOOT_EVIDENCE_END", "")
        )
        .is_err());
        assert!(validate_boot_log(Architecture::Arm64, &format!("{good}\nKernel panic")).is_err());
    }
}
