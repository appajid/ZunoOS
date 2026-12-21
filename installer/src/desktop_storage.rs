//! Grow only the state partition of an authenticated factory template.
use super::{crc32, R};
use std::fs::File;
use std::os::unix::fs::FileExt;

pub const FACTORY_BYTES: u64 = 2756 << 20;
pub const DESKTOP_BYTES: u64 = FACTORY_BYTES + (6144 << 20);
const SECTOR: u64 = 512;

fn field(bytes: &[u8], pos: usize) -> u64 {
    u64::from_le_bytes(bytes[pos..pos + 8].try_into().unwrap())
}
fn set(bytes: &mut [u8], pos: usize, value: u64) {
    bytes[pos..pos + 8].copy_from_slice(&value.to_le_bytes());
}

pub fn expand(disk: &File) -> R<()> {
    let old_last = FACTORY_BYTES / SECTOR - 1;
    let new_last = DESKTOP_BYTES / SECTOR - 1;
    let mut primary = [0; 512];
    let mut backup = [0; 512];
    let mut mbr = [0; 512];
    let mut entries = [0; 16384];
    let mut mirror = [0; 16384];
    disk.read_exact_at(&mut mbr, 0).map_err(|_| "MBR read")?;
    disk.read_exact_at(&mut primary, SECTOR)
        .map_err(|_| "GPT read")?;
    disk.read_exact_at(&mut backup, old_last * SECTOR)
        .map_err(|_| "backup GPT read")?;
    disk.read_exact_at(&mut entries, 2 * SECTOR)
        .map_err(|_| "partition table read")?;
    disk.read_exact_at(&mut mirror, (old_last - 32) * SECTOR)
        .map_err(|_| "backup table read")?;
    for (h, location, alternate, table) in [
        (&primary, 1, old_last, 2),
        (&backup, old_last, 1, old_last - 32),
    ] {
        let mut body = h[..92].to_vec();
        body[16..20].fill(0);
        if &h[..8] != b"EFI PART"
            || h[12..16] != 92u32.to_le_bytes()
            || h[16..20] != crc32(&body).to_le_bytes()
            || h[80..84] != 128u32.to_le_bytes()
            || h[84..88] != 128u32.to_le_bytes()
            || h[88..92] != crc32(&entries).to_le_bytes()
            || field(h, 24) != location
            || field(h, 32) != alternate
            || field(h, 72) != table
            || field(h, 40) != 34
            || field(h, 48) != old_last - 33
        {
            return Err("unexpected factory GPT".into());
        }
    }
    let state = &mut entries[5 * 128..6 * 128];
    let label: Vec<u8> = "ZUNOSTATE"
        .encode_utf16()
        .flat_map(u16::to_le_bytes)
        .collect();
    let start = field(state, 32);
    let end = field(state, 40);
    if start != 4591616
        || end != start + (512 << 11) - 1
        || state[56..56 + label.len()] != label
        || primary[56..72] != backup[56..72]
        || mbr[450] != 0xee
        || mbr[510..512] != [0x55, 0xaa]
        || mbr[454..458] != 1u32.to_le_bytes()
        || mbr[458..462] != (old_last as u32).to_le_bytes()
    {
        return Err("unsupported factory state layout".into());
    }
    if entries != mirror || entries[6 * 128..].iter().any(|byte| *byte != 0) {
        return Err("unexpected factory partitions".into());
    }
    set(
        &mut entries[5 * 128..6 * 128],
        40,
        end + new_last - old_last,
    );
    disk.set_len(DESKTOP_BYTES)
        .map_err(|_| "grow private image")?;
    disk.write_all_at(&[0; 33 * 512], (old_last - 32) * SECTOR)
        .map_err(|_| "clear old backup GPT")?;
    mbr[458..462].copy_from_slice(&(new_last as u32).to_le_bytes());
    disk.write_all_at(&mbr, 0)
        .map_err(|_| "update protective MBR")?;
    for (h, location, alternate, table) in [
        (&mut primary, 1, new_last, 2),
        (&mut backup, new_last, 1, new_last - 32),
    ] {
        set(h, 24, location);
        set(h, 32, alternate);
        set(h, 48, new_last - 33);
        set(h, 72, table);
        h[88..92].copy_from_slice(&crc32(&entries).to_le_bytes());
        h[16..20].fill(0);
        let crc = crc32(&h[..92]);
        h[16..20].copy_from_slice(&crc.to_le_bytes());
        disk.write_all_at(&entries, table * SECTOR)
            .map_err(|_| "write resized GPT table")?;
        disk.write_all_at(h, location * SECTOR)
            .map_err(|_| "write resized GPT header")?;
    }
    disk.sync_all().map_err(|_| "resized image sync".into())
}
