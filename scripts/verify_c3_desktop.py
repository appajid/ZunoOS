#!/usr/bin/env python3
"""Verify both C3 desktop results against rescue provenance and runtime evidence."""
import hashlib
import json
from pathlib import Path

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / 'evidence/c3-desktop-r1'
HEALTH = (b'ZUNO_M9 HEALTHY slot=A version=1.0.0 frame=1 rust_ipc=1 '
          b'persistent_data=1 root_ro=1 builtin_verified=true')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify():
    extraction = json.loads((EVIDENCE / 'rescue-image-audit.json').read_text())
    results = {}
    for arch in ('amd64', 'arm64'):
        folder = EVIDENCE / arch
        record = json.loads((folder / 'runtime.json').read_text())
        assert record['architecture'] == arch and record['physical_ARM64'] == 'pending'
        proof = extraction[arch]
        assert record['rescued_input_sha256'] == proof['installed_image_sha256']
        assert proof['grubenv_matches_rescue_backup'] and proof['rescue_work_mounted_read_only']
        post = EVIDENCE / f'{arch}-post-shutdown-grubenv.txt'
        state = dict(line.split('=', 1) for line in post.read_text().splitlines())
        assert state == proof['preboot_grubenv']
        rescue = ROOT / 'evidence/c3-r1' / proof['rescue_log']
        assert digest(rescue) == proof['rescue_log_sha256']
        rescue_record = json.loads((rescue.parent / f'{arch}-independent-rescue-runtime.json').read_text())
        assert rescue_record['serial_sha256'] == proof['rescue_log_sha256']
        assert rescue_record['revision'] == proof['rescue_work_revision']
        assert all(marker in rescue.read_bytes() for marker in (
            b'C3_MISSING_BOOT_STATE_RESTORED_IN_RESCUE',
            b'C3_INVALID_BOOT_STATE_RESTORED_IN_RESCUE', b'C2_INDEPENDENT_MATRIX_PASS'))
        log = folder / 'desktop.serial.log'
        assert digest(log) == record['serial_sha256']
        assert digest(ROOT / 'scripts/run-c3-desktop-r2.py') == record['controller_sha256']
        raw = log.read_bytes()
        last = 0
        for marker in (b'GRUB_SELECT slot=A', b'M12_ENCRYPTED_STATE_UNLOCKED', HEALTH,
                       b'AUTH_DENIED', b'LOGIN_ACTIVE', b'ZUNO_M110 UNLOCKED',
                       b'ZUNO_A22 FADE_IN_COMPLETE', b'DOCUMENT_OPEN bytes=16',
                       b'LOCK_MAPPED', b'LOGIN_ACTIVE', b'SESSION_LOGOUT',
                       b'CLEANUP_COMPLETE', b'LOGIN_ACTIVE', b'reboot: Power down'):
            last = raw.index(marker, last) + len(marker)
        assert all(marker not in raw for marker in (
            b'M8_DRM_DEVICE_TIMEOUT', b'HEALTH_FAILED', b'CLEANUP_FAILED', b'AB_AGENT_READY', b'C1_AGENT_READY'))
        assert set(record['screenshots']) == {'greeter', 'desktop', 'recovered-note'}
        frames = set()
        for label, frame in record['screenshots'].items():
            path = folder / f'{label}.png'
            assert digest(path) == frame['png_sha256']
            with Image.open(path) as image:
                assert image.size == (1024, 768) and image.format == 'PNG'
                sha = hashlib.sha256(image.convert('RGB').tobytes()).hexdigest()
                assert sha == frame['rgb_sha256'] and sha not in frames
                frames.add(sha)
        results[arch] = {**record, 'post_shutdown_grubenv_sha256': digest(post)}
    return results


if __name__ == '__main__':
    print(json.dumps({'C3_desktop': 'verified', 'architectures': verify()}, indent=2))
