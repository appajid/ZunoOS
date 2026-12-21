#!/usr/bin/env python3
"""Exercise the installed desktop recovered by the independent C3 rescue run."""
import argparse
import hashlib
import json
import os
import pty
import re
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

COMPACT_X86_CPU = 'max,la57=off,erms=off,fsrm=off'
NARROW_VECTOR_FLAGS = ',avx=off,avx2=off,fma=off,f16c=off,vaes=off'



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


def run(arch, image, overlay, evidence, *, exercise=None, authorization=None, qa_share=None,
        image_format='raw', arm_wake_dtb=None, arm_direct_boot=None, gpu_size=(1024,768), profile_disks=(), memory_mib=1024, vcpus=2, shutdown_via_console=False, expected_slot="A", failed_trial_version=None, tcg_cache_mib=None, compact_x86_cpu=False, narrow_x86_vectors=False, equivalent_screens=(), android_io_thread=False, os_io_thread=False, vcpu_qos_plugin=None, serial_tcg=False, preallocate_ram=False):
    if expected_slot not in ("A", "B"):
        raise ValueError("Invalid expected slot")
    if failed_trial_version and expected_slot != 'A':
        raise ValueError('The rollback fixture expects to recover on A')
    arm = arch == 'arm64'
    if narrow_x86_vectors and not compact_x86_cpu:
        raise ValueError('The 128-bit vector profile extends the compact x86 TCG model')
    if compact_x86_cpu and arm:
        raise ValueError('The four-level paging profile requires x86 TCG')
    if tcg_cache_mib is not None and (arm or tcg_cache_mib not in (1024, 1536, 2048)):
        raise ValueError('The translation cache option requires x86 TCG and a supported size')
    if (arm_wake_dtb or arm_direct_boot) and not arm:
        raise ValueError('The ARM wake fixture requires an ARM64 guest')
    if arm_wake_dtb and arm_direct_boot:
        raise ValueError('Select one ARM64 wake fixture')
    keys = json.loads(Path('config/c2-credentials.local.json').read_text())[arch]
    evidence.mkdir(parents=True)
    assert image.is_file() and image.stat().st_mode & 0o077 == 0
    os.umask(0o077)
    subprocess.run(['qemu-img', 'create', '-q', '-f', 'qcow2', '-F', image_format,
                    '-b', str(image.resolve()), str(overlay)], check=True)
    serial_log = evidence / 'desktop.serial.log'
    log = bytearray()
    unlocks_sent = 0
    screenshots = {}
    controller_digest = sha(Path(__file__))
    with tempfile.TemporaryDirectory(prefix='c3-desktop-', dir='/private/tmp') as temp:
        temp = Path(temp)
        master, slave = pty.openpty()
        tty.setraw(slave)
        cpu = 'host' if arm else 'max'
        if compact_x86_cpu:
            cpu = COMPACT_X86_CPU
            if narrow_x86_vectors:
                cpu += NARROW_VECTOR_FLAGS
        command = [
            'qemu-system-aarch64' if arm else 'qemu-system-x86_64',
            '-machine', 'virt' if arm else 'q35', '-accel', 'hvf' if arm else 'tcg',
            '-cpu', cpu, '-m', str(memory_mib), '-smp', str(vcpus),
            '-display', 'none', '-vga', 'none', '-nic', 'none',
            '-chardev', f'serial,id=guest,path={os.ttyname(slave)}',
            '-serial', 'chardev:guest', '-qmp', 'stdio',
            '-device', f'virtio-gpu-pci,xres={gpu_size[0]},yres={gpu_size[1]}', '-device', 'qemu-xhci',
            '-device', 'usb-kbd', '-device', 'usb-tablet',
            '-drive', f'file={overlay.resolve()},format=qcow2,if=virtio,cache=writeback',
            '-object', 'rng-random,id=rng,filename=/dev/urandom', '-device', 'virtio-rng-pci,rng=rng',
        ]
        if tcg_cache_mib is not None:
            command[command.index('-accel')+1] = f'tcg,tb-size={tcg_cache_mib}'
        if preallocate_ram:
            command += ['-object', f'memory-backend-ram,id=guestmem,size={memory_mib}M,prealloc=on',
                        '-numa','node,memdev=guestmem']
        if serial_tcg:
            assert not arm and tcg_cache_mib is not None
            command[command.index('-accel')+1]+=',thread=single'
        if vcpu_qos_plugin is not None:
            assert not arm and vcpus==4
            command+=['-plugin',str(vcpu_qos_plugin.resolve(strict=True))]
        if os_io_thread:
            command += ['-object','iothread,id=os-io,poll-max-ns=0',
                        '-global','virtio-blk-pci.iothread=os-io']
        if profile_disks:
            index = command.index(f'file={overlay.resolve()},format=qcow2,if=virtio,cache=writeback')
            command[index:index+1] = [f'file={overlay.resolve()},format=qcow2,if=none,id=zuno-os,cache=writeback',
                                      '-device', 'virtio-blk-pci,drive=zuno-os,bootindex=1']
        for disk_spec in profile_disks:
            disk, serial, readonly, *format_override = disk_spec
            disk_format = format_override[0] if format_override else 'raw'
            if len(format_override) > 1 or disk_format not in ('raw', 'qcow2'):
                raise ValueError('Unsupported profile disk format')
            device=f'virtio-blk-pci,drive={serial},serial={serial}'
            if android_io_thread and serial=='zuno-droidprofile':
                command += ['-object','iothread,id=android-io,poll-max-ns=0']
                device += ',id=android-runtime,iothread=android-io'
            command += ['-drive', f'if=none,id={serial},format={disk_format},file={disk.resolve()},readonly={"on" if readonly else "off"}',
                        '-device', device]
        if arm_direct_boot:
            kernel, initrd = arm_direct_boot
            command += ['-kernel', str(kernel.resolve()), '-initrd', str(initrd.resolve()),
                        '-append', 'root=/dev/vda4 ro rootfstype=squashfs rauc.slot=A zuno.m9=1 zuno.m12=1 '
                        'console=ttyAMA0 loglevel=4 panic=3 systemd.debug_shell=ttyAMA0 '
                        'systemd.mask=serial-getty@ttyAMA0.service']
        elif arm:
            firmware = Path('/opt/homebrew/share/qemu')
            variables = temp / 'vars.fd'
            subprocess.run(['cp', str(firmware / 'edk2-arm-vars.fd'), str(variables)], check=True)
            command += ['-drive', f'if=pflash,unit=0,format=raw,readonly=on,file={firmware}/edk2-aarch64-code.fd',
                        '-drive', f'if=pflash,unit=1,format=raw,file={variables}']
            if arm_wake_dtb is not None:
                command[command.index('-machine') + 1] = 'virt,acpi=off'
                command += ['-dtb', str(arm_wake_dtb.resolve())]
        if qa_share is not None:
            command += ['-virtfs', f'local,path={qa_share.resolve()},mount_tag=rc2-qa,security_model=none,readonly=on']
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
            nonlocal unlocks_sent
            start = 0
            if unlocks_sent:
                if not failed_trial_version or unlocks_sent != 1:
                    return
                start = log.find(b'ZUNO_M9 GRUB_SELECT slot=A')
                if start < 0:
                    return
            if re.search(rb'Enter passphrase for [^\r\n]+: ', log[start:]):
                # Give the guest's passphrase reader time to configure its tty.
                time.sleep(.5)
                os.write(master, (keys['disk'] + '\n').encode())
                unlocks_sent += 1

        def wait(marker, count=1, timeout=150):
            print(arch, marker, flush=True)
            deadline = time.monotonic() + timeout
            reported = len(log)
            collecting_app_failure = False
            while time.monotonic() < deadline:
                if profile_disks and marker in ("M11_PREPARED", "M11_GUI_LAUNCH", "ZUNO_ANDROID_SETTINGS_REQUESTED"):
                    for line in bytes(log[reported:]).splitlines():
                        if any(word in line for word in (b"Failed", b"Error:", b"COMPAT_ERROR", b"notepad@", b"waydroid", b"android-settings", b"pack.service", b"exit-code", b"NAMESPACE", b"extension image", b"condition check", b":err:", b"APP_WINE", b"lxc-start:")):
                            if all(secret.encode() not in line for secret in keys.values()):
                                print(arch, line[:320].decode(errors="replace"), flush=True)
                    if marker == "ZUNO_ANDROID_SETTINGS_REQUESTED" and b"container failed to start" in log and not collecting_app_failure:
                        collecting_app_failure = True
                        guest_command("tail -100 /state/zuno-android/waydroid.log; echo APP_DIAGNOSTIC_END")
                    if marker == "M11_PREPARED" and b"APP_WINE_DIAGNOSTIC_END" in log:
                        raise RuntimeError("Wine initialization failed; diagnostic captured")
                    if collecting_app_failure and b"APP_DIAGNOSTIC_END" in log:
                        raise RuntimeError("Android container startup failed; diagnostic captured")
                    reported = len(log)
                pump()
                if log.count(marker.encode()) >= count:
                    return
                if marker == ": ZUNO_ANDROID_SETTINGS_REQUESTED\r" and b"]: Android did not finish starting Settings\r" in log:
                    raise RuntimeError("Android launcher reported a cold-start failure")
                if marker == f'ZUNO_M9 HEALTHY slot={expected_slot}' and f'ZUNO_M9 HEALTH_FAILED slot={expected_slot}'.encode() in log:
                    raise RuntimeError(f'Slot {expected_slot} failed its boot-health check')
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

        def capture(label, size=gpu_size):
            time.sleep(.8)
            ppm = temp / 'scanout.ppm'
            qmp.execute('screendump', {'filename': str(ppm)})
            screenshots[label] = png(ppm, evidence / f'{label}.png', size)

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

        def guest_command(value):
            line = (value + '\n').encode()
            if profile_disks and not arm:
                # Avoid overrunning the guest UART FIFO while Android loads the emulated CPU.
                for offset in range(0, len(line), 8):
                    os.write(master, line[offset:offset+8])
                    time.sleep(.025)
            else:
                os.write(master, line)

        try:
            qmp = StdioQMP(process)
            if failed_trial_version:
                for marker in ('ZUNO_M9 GRUB_SELECT slot=B',
                               f'ZUNO_M9 HEALTH_FAILED slot=B version={failed_trial_version} reboot_for_bootloader_fallback=1',
                               'reboot: Restarting system','ZUNO_M9 GRUB_SELECT slot=A'):
                    wait(marker, timeout=480)
            wait(f'ZUNO_M9 HEALTHY slot={expected_slot}', timeout=420)
            wait('GREETER_FRAME')
            capture('greeter')
            if authorization is not None:
                authorization('greeter', qmp, log, action, wait, login, capture, guest_command, type_text)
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
            if authorization is not None:
                authorization('desktop', qmp, log, action, wait, login, capture, guest_command, type_text)
            if exercise is not None:
                exercise(qmp, log, action, wait, login, capture)
            if shutdown_via_console:
                guest_command('systemctl poweroff')
            else:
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
    assert unlocks_sent == (2 if failed_trial_version else 1) and b'M12_ENCRYPTED_STATE_UNLOCKED' in log
    if failed_trial_version:
        markers = [b'ZUNO_M9 GRUB_SELECT slot=B', b'M12_ENCRYPTED_STATE_UNLOCKED',
                   f'ZUNO_M9 HEALTH_FAILED slot=B version={failed_trial_version} reboot_for_bootloader_fallback=1'.encode(),
                   b'reboot: Restarting system', b'ZUNO_M9 GRUB_SELECT slot=A', b'M12_ENCRYPTED_STATE_UNLOCKED',
                   b'ZUNO_M9 CONFIRM_MARKED slot=A', b'ZUNO_M9 HEALTHY slot=A']
        offset = 0
        for marker in markers:
            offset = log.index(marker, offset) + len(marker)
        assert log.count(b'ZUNO_M9 GRUB_SELECT slot=') == log.count(b'M12_ENCRYPTED_STATE_UNLOCKED') == 2
        assert log.count(b'HEALTH_FAILED') == log.count(b'reboot: Restarting system') == 1
        assert b'HEALTHY slot=B' not in log and b'CONFIRM_MARKED slot=B' not in log
    else:
        assert b'HEALTH_FAILED' not in log
    assert arm_direct_boot or f'ZUNO_M9 GRUB_SELECT slot={expected_slot}'.encode() in log
    assert all(marker not in log for marker in (b'M8_DRM_DEVICE_TIMEOUT',
               b'CLEANUP_FAILED', b'BUG:', b'status=11/SEGV', b'AB_AGENT_READY', b'C1_AGENT_READY'))
    # Re-entering the same UI state can legitimately produce an identical frame.
    seen_frames = {}
    groups = (('guard-held', 'after-suspend-locked'), *equivalent_screens)
    for label, screenshot in screenshots.items():
        frame = screenshot['rgb_sha256']
        if frame in seen_frames:
            previous = seen_frames[frame]
            assert any(previous in group and label in group for group in groups), (previous, label)
        else:
            seen_frames[frame] = label
    record = {
        'result': 'desktop application profile QA' if profile_disks else 'verified graphical login and desktop health after C3 rescue',
        'architecture': arch, 'slot': expected_slot, 'qemu_version': qmp.version,
        'guest_memory_mib': memory_mib, 'guest_vcpus': vcpus, 'serial_sha256': sha(serial_log),
        'rescued_input_sha256': sha(image), 'controller_sha256': controller_digest,
        'screenshots': screenshots, 'physical_ARM64': 'pending',
    }
    if failed_trial_version:
        record.update(result='verified automatic rollback and graphical recovery', failed_trial_version=failed_trial_version,
                      boot_sequence=['B','A'], guest_restarts=1)
    (evidence / 'runtime.json').write_text(json.dumps(record, indent=2) + '\n')
    print(arch, 'C3_DESKTOP_PASS', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('arch', choices=['amd64', 'arm64'])
    parser.add_argument('image', type=Path)
    parser.add_argument('overlay', type=Path)
    parser.add_argument('evidence', type=Path)
    run(**vars(parser.parse_args()))
