use std::collections::BTreeMap;
#[derive(Debug, PartialEq)]
pub struct Manifest {
    pub arch: String,
    pub sha: String,
}
pub fn parse(s: &str) -> Result<Manifest, String> {
    if s.len() > 4096 || !s.is_ascii() {
        return Err("manifest encoding or size".into());
    }
    let mut m = BTreeMap::new();
    for line in s.lines() {
        let (k, v) = line.split_once('=').ok_or("manifest syntax")?;
        if v.is_empty() || m.insert(k, v).is_some() {
            return Err("empty or duplicate field".into());
        }
    }
    if m.len() != 7
        || m.get("schema") != Some(&"1")
        || m.get("id") != Some(&"org.zunoos.Settings")
        || m.get("version") != Some(&"1")
        || m.get("executable") != Some(&"zuno-settings")
        || m.get("permission") != Some(&"file.open.readonly")
    {
        return Err("unsupported manifest contract".into());
    }
    let arch = *m.get("architecture").ok_or("architecture")?;
    if !["amd64", "arm64"].contains(&arch) {
        return Err("architecture".into());
    }
    let sha = *m.get("sha256").ok_or("sha256")?;
    if sha.len() != 64
        || !sha
            .bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
    {
        return Err("sha256".into());
    }
    Ok(Manifest {
        arch: arch.into(),
        sha: sha.into(),
    })
}
#[cfg(test)]
mod tests {
    use super::*;
    fn good() -> String {
        format!("schema=1\nid=org.zunoos.Settings\nversion=1\narchitecture=arm64\nexecutable=zuno-settings\npermission=file.open.readonly\nsha256={}\n","a".repeat(64))
    }
    #[test]
    fn valid() {
        assert!(parse(&good()).is_ok());
    }
    #[test]
    fn duplicate() {
        assert!(parse(&(good() + "schema=1\n")).is_err());
    }
    #[test]
    fn traversal() {
        assert!(parse(&good().replace("executable=zuno-settings", "executable=../evil")).is_err());
    }
    #[test]
    fn unknown() {
        assert!(parse(&good().replace("version=1", "other=1")).is_err());
    }
    #[test]
    fn permission() {
        assert!(parse(&good().replace("readonly", "write")).is_err());
    }
    #[test]
    fn architecture() {
        assert!(parse(&good().replace("arm64", "riscv")).is_err());
    }
    #[test]
    fn digest() {
        assert!(parse(&good().replace(&"a".repeat(64), "bad")).is_err());
    }
    #[test]
    fn size() {
        assert!(parse(&"x".repeat(4097)).is_err());
    }
    #[test]
    fn nonascii() {
        assert!(parse(&(good() + "é")).is_err());
    }
}
