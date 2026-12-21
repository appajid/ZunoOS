"""Validate ordinary-boot logs, QEMU image chains and visible application results."""
import hashlib
import json
import subprocess
import struct
from pathlib import Path

from PIL import Image

project = Path(__file__).resolve().parents[1]
report = (project/'build/fresh-apps-1310-r1').resolve()
drives = Path('/Volumes/Seagate/ZunoOS-fresh-apps-1310-r1')


def sha(path):
    with path.open('rb') as source:
        return hashlib.file_digest(source, 'sha256').hexdigest()


def ordered(path, markers):
    data = path.read_bytes()
    offset = 0
    for marker in markers:
        position = data.find(marker.encode(), offset)
        if position < 0:
            raise ValueError(f'{path} is missing {marker}')
        offset = position + len(marker)
    return sha(path)


def visible(path, phrase, area=None):
    import io
    with Image.open(path) as image:
        if image.size != (1024, 768):
            raise ValueError(f'Unexpected desktop dimensions in {path}')
        buffer = io.BytesIO()
        (image.crop(area) if area else image).convert('RGB').save(buffer, format='PNG')
    text = subprocess.check_output(['tesseract', 'stdin', 'stdout', '--psm', '11'],
                                   input=buffer.getvalue(), stderr=subprocess.DEVNULL).decode()
    if phrase not in ' '.join(text.lower().split()):
        raise ValueError(f'Missing visible {phrase!r} in {path}')
    return sha(path)


def unchanged_system_slots(base, disk, *, gpt_source=None):
    with (gpt_source or base).open('rb') as source:
        source.seek(512)
        header = source.read(512)
        if header[:8] != b'EFI PART':
            raise ValueError('Missing GPT')
        lba, count, size = struct.unpack_from('<QII', header, 72)
        source.seek(lba * 512)
        slots = {}
        for _ in range(count):
            entry = source.read(size)
            label = entry[56:128].decode('utf-16-le').rstrip(chr(0))
            if label in ('ZUNO_ROOT_A', 'ZUNO_ROOT_B'):
                start, end = struct.unpack_from('<QQ', entry, 32)
                slots[label] = (start * 512, (end + 1) * 512)
    chain = json.loads(subprocess.check_output(['qemu-img','info','--backing-chain','--output=json',disk]))
    if Path(chain[-1]['filename']) != base or len(slots) != 2:
        raise ValueError('Wrong root image chain')
    extents = json.loads(subprocess.check_output(['qemu-img','map','--output=json',disk]))
    for first, last in slots.values():
        inherited = sum(max(0, min(last,e['start']+e['length']) - max(first,e['start']))
                        for e in extents if e['depth'] == len(chain)-1)
        if inherited != last-first:
            raise ValueError(f'System slot differs from provisioned disk in {disk}')
    return sorted(slots)


def run(arch, app, installation, reboot):
    directory = report/arch
    baseline = json.loads((directory/'provision-r2/verification.json').read_text())
    capacity = json.loads((directory/'capacity-2/verified.json').read_text())
    android = app == 'notepad'
    note = 'maple river ' + ('east' if arch == 'arm64' else 'west')
    result = dict(architecture=arch, app=app, signed_root_sha256=baseline['root_sha256'],
                  available_kib_before_install=capacity['available_kib'])
    for phase, label, parent in [('install', installation, 'capacity-2'), ('cold_boot', reboot, installation)]:
        folder = directory/label
        disk = drives/arch/(label+'.qcow2')
        info = json.loads(subprocess.check_output(['qemu-img','info','--output=json',disk]))
        if Path(info['full-backing-filename']) != drives/arch/(parent+'.qcow2') or disk.stat().st_mode & 0o222:
            raise ValueError(f'Unexpected parent or unclosed disk {disk}')
        check = json.loads(subprocess.check_output(['qemu-img','check','--output=json',disk]))
        if any(check.get(n,0) for n in ('corruptions','leaks','check-errors')):
            raise RuntimeError(f'QEMU disk check failed {disk}')
        markers = ['M12_ENCRYPTED_STATE_UNLOCKED','ZUNO_M9 HEALTHY slot=A version=1.3.10','LOGIN_ACTIVE']
        if phase == 'install':
            markers += ['ZUNO_GUIDED REVIEW','ZUNO_GUIDED CONFIRMED','ZUNO_GUIDED INSTALLED']
        if android:
            markers += ['ZUNO_GUIDED APK_ICON','ZUNO_ANDROID_TABLET','ZUNO_APK_LAUNCHED']
        else:
            markers += ['ZUNO_GUIDED ICON','ZUNO_WINDOWS LAUNCH']
        markers.append('reboot: Power down')
        serial = ordered(folder/'boot.log', markers)
        slots = unchanged_system_slots(drives/arch/'fresh.raw',disk)
        if phase == 'cold_boot' and b'ZUNO_GUIDED CONFIRMED' in (folder/'boot.log').read_bytes():
            raise ValueError('Reinstallation during cold-boot verification')
        if android:
            screen = folder/('saved.png' if phase == 'install' else 'reopened.png')
            screen_hash = visible(screen, note, (345,120,997,235))
            if phase == 'cold_boot':
                visible(screen,note,(20,120,340,215))
            result['note'] = note
        else:
            screen = folder/'manager.png'
            screen_hash = visible(screen, 'extract')
            visible(screen, 'favorites')
            visible(screen, 'delete')
        result[phase]=dict(disk=str(disk),parent=str(info['full-backing-filename']),qcow2_check='pass',slots_inherited_from_fresh_disk=slots,
                           log_sha256=serial,screenshot=str(screen.relative_to(report)),screenshot_sha256=screen_hash)
    return result


if __name__ == '__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arch',choices=['amd64','arm64'])
    parser.add_argument('app',choices=['7zip','notepad'])
    parser.add_argument('installation')
    parser.add_argument('reboot')
    args=vars(parser.parse_args())
    result=run(**args)
    destination=report/args['arch']/args['reboot']/'verified.json'
    payload=(json.dumps(result,indent=2)+'\n').encode()
    destination.write_bytes(payload)
    assert destination.read_bytes() == payload
    print(destination)
