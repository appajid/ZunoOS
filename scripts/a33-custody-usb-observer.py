#!/usr/bin/env python3
"""Record one physical disk disconnect and remount for a prepared custody test."""

import argparse
import json
from pathlib import Path
import plistlib
import subprocess
import time


def ioreg(usb_only):
    command = ["/usr/sbin/ioreg", "-p", "IOUSB" if usb_only else "IOService", "-a", "-l"]
    if not usb_only:
        command += ["-r", "-c", "IOUSBHostDevice", "-w0"]
    data = plistlib.loads(subprocess.check_output(command, timeout=10))
    return data if isinstance(data, list) else [data]


def walk(entries, usb=None):
    for entry in entries:
        device = entry if entry.get("IOObjectClass") == "IOUSBHostDevice" else usb
        yield entry, device
        yield from walk(entry.get("IORegistryEntryChildren", []), device)


def usb_identity(entry):
    return entry["idVendor"], entry["idProduct"], entry["USB Serial Number"]


def disk_info(volume):
    result = subprocess.run(
        ["/usr/sbin/diskutil", "info", "-plist", str(volume)],
        capture_output=True, timeout=10,
    )
    if result.returncode:
        return None
    info = plistlib.loads(result.stdout)
    if info.get("MountPoint") == str(volume) and info.get("VolumeUUID"):
        return info
    return None


def usb_for_disk(disk):
    matches = [
        device for entry, device in walk(ioreg(usb_only=False))
        if entry.get("BSD Name") == disk and device is not None
    ]
    if len(matches) > 1:
        raise RuntimeError(f"cannot map {disk} to a unique USB attachment")
    return matches[0] if matches else None


def save_event(evidence, filename, event):
    interim = evidence / f".{filename}.tmp"
    interim.write_text(json.dumps(event, indent=2) + "\n")
    interim.rename(evidence / filename)


def observe(volume, evidence):
    prepared = json.loads((evidence / "backup-prepared.json").read_text())
    if prepared["mountpoint"] != str(volume) or (evidence / "usb-cycle.json").exists():
        raise RuntimeError("backup preparation does not match a fresh test on this volume")
    before = disk_info(volume)
    if before is None or before.get("Internal") or before.get("BusProtocol") != "USB":
        raise RuntimeError("expected a mounted external USB volume")
    device = usb_for_disk(before["DeviceIdentifier"])
    if device is None:
        raise RuntimeError("cannot map the selected volume to its USB device")
    identity = usb_identity(device)
    if not identity[2]:
        raise RuntimeError("the USB device does not report a serial number")
    original_attachment = device["IORegistryEntryID"]
    original_fs = volume.stat().st_dev
    physical_disks = [store["APFSPhysicalStore"] for store in before["APFSPhysicalStores"]]
    print(
        f"USB_MONITOR_ARMED volume={before['DeviceIdentifier']} "
        f"physical_store={','.join(physical_disks)} attachment={original_attachment}",
        flush=True,
    )
    saw_absence_at = None
    deadline = time.monotonic() + 1700
    disconnected_streak = 0
    while time.monotonic() < deadline:
        matches = [
            entry for entry, _ in walk(ioreg(usb_only=True))
            if entry.get("IOObjectClass") == "IOUSBHostDevice"
            and (entry.get("idVendor"), entry.get("idProduct"), entry.get("USB Serial Number")) == identity
        ]
        if not matches:
            disconnected_streak += 1
            if disconnected_streak == 2 and not saw_absence_at:
                if volume.exists() and volume.stat().st_dev == original_fs:
                    raise RuntimeError("USB disappeared while the selected volume was still mounted")
                saw_absence_at = time.time()
                save_event(evidence, "usb-disconnected.json", {
                    "backup_sha256": prepared["backup_sha256"],
                    "volume_uuid": before["VolumeUUID"],
                    "usb_attachment_before": original_attachment,
                    "usb_absent_at_unix": saw_absence_at,
                })
                print("PHYSICAL_USB_DISCONNECT_OBSERVED", flush=True)
        else:
            disconnected_streak = 0
        if saw_absence_at and len(matches) == 1 and volume.exists():
            attachment = matches[0]["IORegistryEntryID"]
            if attachment != original_attachment and (after := disk_info(volume)):
                if after["VolumeUUID"] != before["VolumeUUID"]:
                    raise RuntimeError("a different volume mounted at the selected path")
                store, = after["APFSPhysicalStores"]
                attached = usb_for_disk(store["APFSPhysicalStore"])
                if attached is None:
                    time.sleep(0.75)
                    continue
                if attached["IORegistryEntryID"] != attachment or usb_identity(attached) != identity:
                    raise RuntimeError("the remounted volume belongs to a different USB attachment")
                observed = {
                    "mountpoint": str(volume),
                    "backup_sha256": prepared["backup_sha256"],
                    "volume_uuid": before["VolumeUUID"],
                    "volume_before": before["DeviceIdentifier"],
                    "volume_after": after["DeviceIdentifier"],
                    "usb_attachment_before": original_attachment,
                    "usb_attachment_after": attachment,
                    "usb_absent_at_unix": saw_absence_at,
                    "remounted_at_unix": time.time(),
                    "usb_disconnect_observed": True,
                    "same_volume_uuid_and_usb_identity": True,
                }
                save_event(evidence, "usb-cycle.json", observed)
                print("SAME_USB_VOLUME_REMOUNTED", flush=True)
                return
        time.sleep(0.75)
    raise TimeoutError("physical disconnect and same-volume remount were not observed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--volume", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    observe(args.volume, args.evidence)
