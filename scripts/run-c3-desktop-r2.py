#!/usr/bin/env python3
"""Exercise the installed desktop recovered by the independent C3 rescue run."""
import argparse
import hashlib
import json
import os
import pty
import select
import subprocess
import tempfile
import threading
import time
import tty
from pathlib import Path

from m110_screenshot import png
from test_desktop import chord
from test_graphics import QMP


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


class StdioQMP(QMP):
    """Use inherited pipes for QMP and a separate raw PTY for guest serial."""

    def __init__(self, process):
        self.process = process
        self.pending = b''
        self.events = []
        self.version = self.receive()['QMP']['version']['qemu']
        self.execute('qmp_capabilities')

    def receive(self):
        deadline = time.monotonic() + 20
        while b'\n' not in self.pending:
            if not select.select([self.process.stdout], [], [], max(0, deadline - time.monotonic()))[0]:
                raise TimeoutError('QMP response')
            chunk = os.read(self.process.stdout.fileno(), 65536)
            if not chunk:
                raise RuntimeError('QMP pipe closed')
            self.pending += chunk
        line, self.pending = self.pending.split(b'\n', 1)
        return json.loads(line)

    def execute(self, command, arguments=None):
        request = json.dumps({'execute': command, 'arguments': arguments or {}})
        self.process.stdin.write((request + '\n').encode())
        self.process.stdin.flush()
        while True:
            reply = self.receive()
            if 'event' in reply:
                self.events.append(reply)
            elif 'error' in reply:
                raise RuntimeError(f'QMP command failed: {command}')
            else:
                return reply['return']


def run(arch, image, overlay, evidence):
    arm = arch == 'arm64'
    keys = json.loads(Path('config/c2-credentials.local.json').read_text())[arch]
    evidence.mkdir(parents=True)
    assert image.is_file() and image.stat().st_mode & 0o077 == 0
    os.umask(0o077)
    subprocess.run(['qemu-img', 'create', '-q', '-f', 'qcow2', '-F', 'raw',
                    '-b', str(image.resolve()), str(overlay)], check=True)
    serial_log = evidence / 'desktop.serial.log'
    log = bytearray()
    disk_sent = False
    screenshots = {}
    controller_digest = sha(Path(__file__))
    with tempfile.TemporaryDirectory(prefix='c3-desktop-', dir='/private/tmp') as temp:
        temp = Path(temp)
        master, slave = pty.openpty()
        tty.setraw(slave)
        command = [
            'qemu-system-aarch64' if arm else 'qemu-system-x86_64',
            '-machine', 'virt' if arm else 'q35', '-accel', 'hvf' if arm else 'tcg',
            '-cpu', 'host' if arm else 'max', '-m', '1024', '-smp', '2',
            '-display', 'none', '-vga', 'none', '-nic', 'none',
            '-chardev', f'serial,id=guest,path={os.ttyname(slave)}',
            '-serial', 'chardev:guest', '-qmp', 'stdio',
            '-device', 'virtio-gpu-pci,xres=1024,yres=768', '-device', 'qemu-xhci',
            '-device', 'usb-kbd', '-device', 'usb-tablet',
            '-drive', f'file={overlay.resolve()},format=qcow2,if=virtio,cache=writeback',
            '-object', 'rng-random,id=rng,filename=/dev/urandom', '-device', 'virtio-rng-pci,rng=rng',
        ]
        if arm:
            firmware = Path('/opt/homebrew/share/qemu')
            variables = temp / 'vars.fd'
            subprocess.run(['cp', str(firmware / 'edk2-arm-vars.fd'), str(variables)], check=True)
            command += ['-drive', f'if=pflash,unit=0,format=raw,readonly=on,file={firmware}/edk2-aarch64-code.fd',
                        '-drive', f'if=pflash,unit=1,format=raw,file={variables}']
        with (evidence / 'qemu.stderr.log').open('xb') as errors:
            process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=errors)

        stop_reader = threading.Event()

        def read_serial():
            while not stop_reader.is_set():
                if select.select([master], [], [], .1)[0]:
                    log.extend(os.read(master, 65536))

        reader = threading.Thread(target=read_serial)
        reader.start()

        def pump():
            nonlocal disk_sent
            if not disk_sent and b'Enter passphrase for ' in log:
                os.write(master, (keys['disk'] + '\n').encode())
                disk_sent = True

        def wait(marker, count=1, timeout=150):
            print(arch, marker, flush=True)
            deadline = time.monotonic() + timeout
            while time.monotonic() < deadline:
                pump()
                if log.count(marker.encode()) >= count:
                    return
                if process.poll() is not None:
                    raise RuntimeError(f'Guest exited before {marker}')
                time.sleep(.05)
            raise TimeoutError(marker)

        def action(marker, send):
            pump()
            count = log.count(marker.encode())
            send()
            wait(marker, count + 1)

        def type_text(value):
            for char in value:
                if char.isupper():
                    chord(qmp, 'shift', char.lower())
                else:
                    qmp.key({' ': 'spc', '.': 'dot', '-': 'minus'}.get(char, char))

        def capture(label):
            time.sleep(.8)
            ppm = temp / 'scanout.ppm'
            qmp.execute('screendump', {'filename': str(ppm)})
            screenshots[label] = png(ppm, evidence / f'{label}.png', (1024, 768))

        def login():
            unlocks = log.count(b'ZUNO_M110 UNLOCKED')
            type_text(keys['login'])
            action('LOGIN_ACTIVE', lambda: qmp.key('ret'))
            wait('ZUNO_M110 UNLOCKED', unlocks + 1)
            deadline = time.monotonic() + 30
            while log.rfind(b'ZUNO_A22 FADE_IN_COMPLETE') < log.rfind(b'ZUNO_M110 UNLOCKED'):
                if process.poll() is not None or time.monotonic() >= deadline:
                    raise RuntimeError('Desktop fade did not finish after login')
                time.sleep(.05)

        try:
            qmp = StdioQMP(process)
            wait('ZUNO_M9 HEALTHY slot=A', timeout=420)
            wait('GREETER_FRAME')
            capture('greeter')
            type_text('wrong123')
            action('AUTH_DENIED', lambda: qmp.key('ret'))
            qmp.key('esc')
            login()
            capture('desktop')
            action('ZUNO_DESKTOP PAGE id=1', lambda: chord(qmp, 'ctrl', '1'))
            chord(qmp, 'ctrl', 'f')
            type_text('c2-persistence.txt')
            wait('matches=1')
            qmp.key('ret')
            action('DOCUMENT_OPEN bytes=16', lambda: qmp.key('ret'))
            capture('recovered-note')
            qmp.key('esc')
            qmp.key('esc')
            action('LOCK_MAPPED', lambda: chord(qmp, 'meta_l', 'l'))
            login()
            chord(qmp, 'alt', 'f')
            qmp.key('end')
            greeters = log.count(b'GREETER_FRAME')
            action('SESSION_LOGOUT', lambda: qmp.key('ret'))
            wait('CLEANUP_COMPLETE')
            wait('GREETER_FRAME', greeters + 1)
            login()
            chord(qmp, 'alt', 'f')
            qmp.key('home')
            for _ in range(9):
                qmp.key('down')
            action('ZUNO_DESKTOP PAGE id=5', lambda: qmp.key('ret'))
            qmp.key('home')
            for key in ('right', 'right', 'ret', 'right', 'ret'):
                qmp.key(key)
            wait('reboot: Power down')
            assert process.wait(timeout=30) == 0
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=10)
            stop_reader.set()
            reader.join(timeout=2)
            os.close(master)
            os.close(slave)
            if any(secret.encode() in log for secret in keys.values()):
                raise RuntimeError('Serial evidence withheld because it contains a test credential')
            serial_log.write_bytes(log)
    assert disk_sent and b'M12_ENCRYPTED_STATE_UNLOCKED' in log and b'ZUNO_M9 GRUB_SELECT slot=A' in log
    assert all(marker not in log for marker in (b'HEALTH_FAILED', b'M8_DRM_DEVICE_TIMEOUT',
               b'CLEANUP_FAILED', b'BUG:', b'status=11/SEGV', b'AB_AGENT_READY', b'C1_AGENT_READY'))
    assert len({item['rgb_sha256'] for item in screenshots.values()}) == len(screenshots)
    record = {
        'result': 'verified graphical login and desktop health after C3 rescue',
        'architecture': arch, 'slot': 'A', 'qemu_version': qmp.version,
        'guest_memory_mib': 1024, 'serial_sha256': sha(serial_log),
        'rescued_input_sha256': sha(image), 'controller_sha256': controller_digest,
        'screenshots': screenshots, 'physical_ARM64': 'pending',
    }
    (evidence / 'runtime.json').write_text(json.dumps(record, indent=2) + '\n')
    print(arch, 'C3_DESKTOP_PASS', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('arch', choices=['amd64', 'arm64'])
    parser.add_argument('image', type=Path)
    parser.add_argument('overlay', type=Path)
    parser.add_argument('evidence', type=Path)
    run(**vars(parser.parse_args()))
