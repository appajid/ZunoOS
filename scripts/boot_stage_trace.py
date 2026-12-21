"""Host-side monotonic timing for ordinary signed QEMU boots."""
from contextlib import contextmanager
import threading
import time

MARKERS = {
    'slot': b'GRUB_SELECT slot=B', 'initramfs': b'Loading, please wait',
    'drivers': b'Begin: Loading essential drivers', 'root': b'Begin: Mounting root file system',
    'init_bottom': b'Begin: Running /scripts/init-bottom', 'trial0': b'M12_BOOT_TRIAL slot=B try=0',
    'prompt': b'Enter passphrase for /dev/vda6:', 'trial1': b'M12_BOOT_TRIAL slot=B try=1',
    'unlocked': b'M12_ENCRYPTED_STATE_UNLOCKED', 'systemd': b'systemd[1]:',
    'weston': b']: Date: ', 'greeter': b'GREETER_FRAME mono='
}


def watch(log, done, times, gaps):
    # Observe only existing output markers. Never record console input.
    while not log.exists():
        if done.wait(.02):
            return
    with log.open('rb') as stream:
        tail = b''
        last = time.monotonic()
        while not done.is_set() and 'greeter' not in times:
            block = stream.read()
            now = time.monotonic()
            gaps.append(now-last)
            last = now
            if block:
                data = tail + block
                for key, token in MARKERS.items():
                    if key not in times and token in data:
                        times[key] = now
                tail = data[-80:]
            done.wait(.05)


@contextmanager
def trace_boot(log):
    done = threading.Event()
    seen, gaps = {}, []
    watcher = threading.Thread(target=watch, args=(log, done, seen, gaps))
    watcher.start()
    try:
        yield seen
    finally:
        done.set()
        watcher.join()
    missing = set(MARKERS) - seen.keys()
    if missing or seen.get('key_sent') is None:
        raise RuntimeError(f'Incomplete boot trace in {log}: {sorted(missing)} or absent key timestamp')
    first = seen['slot']
    offsets = {key: round(seen[key]-first, 3) for key in (*MARKERS, 'key_sent')}
    seen.clear()
    seen.update(host_seconds_from_grub=offsets, max_sampling_gap_s=round(max(gaps),3))
