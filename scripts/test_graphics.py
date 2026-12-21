#!/usr/bin/env python3
"""Real DRM/virtio graphics acceptance via QMP; stdlib only. No guest network."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import statistics
import struct
import subprocess
import tempfile
import time
import zlib

REPO = Path(__file__).resolve().parents[1]


def error_text(text, fault):
    marker='M3_FAULT_INJECT compositor-sigkill'
    if fault and marker in text:
        before,after=text.split(marker,1)
        after=re.sub(r'ZUNO_M3 ERROR mono=[\d.]+ Wayland disconnected',
                     'EXPECTED_DISCONNECT_AFTER_INJECTED_FAILURE',after)
        return before+marker+after
    return text


class QMP:
    def __init__(self, path):
        self.sock = socket.socket(socket.AF_UNIX)
        self.sock.settimeout(10)
        self.sock.connect(str(path))
        self.file = self.sock.makefile('rwb', buffering=0)
        json.loads(self.file.readline())
        self.events = []
        self.execute('qmp_capabilities')

    def execute(self, command, arguments=None):
        self.file.write((json.dumps({'execute': command, 'arguments': arguments or {}})+'\n').encode())
        while True:
            value = json.loads(self.file.readline())
            if 'event' in value:
                self.events.append(value)
                continue
            if 'error' in value:
                raise RuntimeError(f'QMP {command}: {value}')
            return value['return']

    def key(self, name):
        for down in [True, False]:
            self.execute('input-send-event', {'events': [{'type': 'key', 'data': {'down': down, 'key': {'type': 'qcode', 'data': name}}}]})
            time.sleep(.08)

    def click(self, x, y, w=1024, h=768):
        self.execute('input-send-event', {'events': [
            {'type': 'abs', 'data': {'axis': 'x', 'value': round(x*32767/(w-1))}},
            {'type': 'abs', 'data': {'axis': 'y', 'value': round(y*32767/(h-1))}}]})
        time.sleep(.15)
        for down in [True, False]:
            self.execute('input-send-event', {'events': [{'type': 'btn', 'data': {'down': down, 'button': 'left'}}]})
            time.sleep(.15)

    def close(self):
        self.file.close()
        self.sock.close()


def png_from_ppm(source, target, expected_size=(1024, 768)):
    # QEMU P6 screenshot; parse only header whitespace, never strip pixel bytes.
    data = source.read_bytes()
    match = re.match(rb'P6\s+(\d+)\s+(\d+)\s+255\n', data)
    if not match:
        raise ValueError('invalid screenshot header')
    w, h = map(int, match.groups())
    pixels = data[match.end():]
    if len(pixels) != w*h*3 or (w,h) != expected_size:
        raise ValueError('unexpected screenshot size')
    def chunk(kind, payload):
        return struct.pack('>I',len(payload))+kind+payload+struct.pack('>I',zlib.crc32(kind+payload)&0xffffffff)
    rows = b''.join(b'\0'+pixels[y*w*3:(y+1)*w*3] for y in range(h))
    target.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(rows))+chunk(b'IEND',b''))
    # A real composed screen, not a black/blank scanout.
    if len(set(pixels[i:i+3] for i in range(0,len(pixels),3))) < 100:
        raise ValueError('blank/low-detail scanout')
    return hashlib.sha256(pixels).hexdigest()


def samples(text, phase='M3', settle=59.9):
    values=[]
    for number in range(1,4):
        matches = list(re.finditer(rf'{phase}_SAMPLE_BEGIN={number} uptime=([\d.]+)(.*?){phase}_SAMPLE_END={number}',text,re.S))
        if len(matches)!=1:
            raise ValueError('missing/duplicate RAM snapshot')
        m=matches[0]
        pairs=re.findall(r'^(MemTotal|MemAvailable|MemFree|Cached|SReclaimable|Shmem|Slab|KernelStack|PageTables):\s+(\d+) kB',m[2],re.M)
        fields={k:int(v) for k,v in pairs}
        if len(pairs)!=9 or len(fields)!=9 or not 0 < fields['MemAvailable'] <= fields['MemTotal'] <= 1048576:
            raise ValueError('invalid guest memory')
        cpu=re.search(r'^cpu\s+([\d ]+)',m[2],re.M)
        if not cpu: raise ValueError('missing CPU counters')
        values.append({'uptime':float(m[1]), 'meminfo_kib':fields,'ram_mib':(fields['MemTotal']-fields['MemAvailable'])/1024, 'cpu':list(map(int,cpu[1].split()))})
    ready=float(re.search(rf'{phase}_READY uptime=([\d.]+)',text)[1])
    if values[0]['uptime']-ready<settle or any(values[i]['uptime']-values[i-1]['uptime']<4.9 for i in (1,2)):
        raise ValueError('inadequate settling/sample interval')
    if max(x['ram_mib'] for x in values)-min(x['ram_mib'] for x in values)>5:
        raise ValueError('RAM stability gate exceeded 5 MiB')
    a,b=values[0]['cpu'],values[-1]['cpu']
    delta=[y-x for x,y in zip(a,b)]
    if any(x<0 for x in delta) or sum(delta[:8])<=0: raise ValueError('invalid CPU delta')
    return values, 100*(delta[3]+delta[4])/sum(delta[:8])


def validate(text, arch, fault=False):
    # systemd journal+console prefixes each cat/printf line with its sender.
    text='\n'.join(re.split(r'(?:boot-evidence|weston|zuno-session)\[\d+\]: ',line,maxsplit=1)[-1]
                   for line in text.replace('\r','').splitlines())
    expected='x86_64' if arch=='amd64' else 'aarch64'
    if f'M3_GUEST arch={expected}' not in text: raise ValueError('wrong architecture')
    errors=error_text(text,fault)
    if 'M3_ERROR' in errors or 'ZUNO_M3 ERROR' in errors: raise ValueError('guest reported error')
    if 'Kernel panic' in text or 'Fontconfig error:' in text: raise ValueError('kernel/font cache error')
    if 'fsck not present' in text or 'zunoos-root: clean' not in text: raise ValueError('missing root filesystem check')
    frame=re.search(r'ZUNO_M3 FRAME mono=([\d.]+) width=1024 height=768',text)
    if not frame: raise ValueError('no full-size frame callback')
    ready=float(re.search(r'M3_READY uptime=([\d.]+)',text)[1])
    if not 0<float(frame[1])<=ready+.1: raise ValueError('invalid frame/readiness ordering')
    if not re.search(r'ZUNO_M3 CONNECTED mono=[\d.]+ uid=(?!0\b)\d+',text): raise ValueError('client must be nonroot')
    if 'User=zuno' not in text: raise ValueError('compositor must be nonroot')
    failed=re.search(r'M3_FAILED_UNITS_BEGIN\s*(.*?)M3_FAILED_UNITS_END',text,re.S)
    if not failed or failed[1].strip(): raise ValueError('failed system units before input')
    logout=re.search(r'M3_LOGOUT_CHECK_BEGIN(.*?)M3_LOGOUT_CHECK_END',text,re.S)
    if not logout: raise ValueError('missing session teardown verification')
    expected_state='ActiveState=failed' if fault else 'ActiveState=inactive'
    expected_result='Result=signal' if fault else 'Result=success'
    if expected_state not in logout[1] or expected_result not in logout[1]: raise ValueError('wrong teardown result')
    if not fault:
        for marker in ['source=keyboard selected=', 'source=pointer selected=', 'ZUNO_M3 LOGOUT', 'ZUNO_M3 EXIT']:
            if marker not in text: raise ValueError('missing input/logout proof: '+marker)
        if 'ExecMainStatus=0' not in logout[1]: raise ValueError('nonzero compositor exit')
        actions=[int(x) for x in re.findall(r'ZUNO_M3 ACTION[^\n]+ actions=(\d+)',text.split('M3_LOGOUT_CHECK_BEGIN')[0])]
        if actions!=list(range(1,22)): raise ValueError('input actions missing, duplicated or reordered')
    elif 'M3_FAULT_INJECT compositor-sigkill' not in text:
        raise ValueError('fault was not injected')
    snapshots,idle=samples(text)
    warm,warm_idle=(None,None) if fault else samples(text,'M3_WARM',9.9)
    if idle<95 or (warm_idle is not None and warm_idle<95): raise ValueError('idle CPU gate failed')
    if max(x['ram_mib'] for x in snapshots+(warm or []))>500: raise ValueError('RAM budget exceeded 500 MiB')
    if warm and statistics.median(x['ram_mib'] for x in warm)-statistics.median(x['ram_mib'] for x in snapshots)>16:
        raise ValueError('post-input memory growth exceeded 16 MiB')
    draws=[int(x) for x in re.findall(r'ZUNO_M3 DRAW mono=[\d.]+ count=(\d+)',text)]
    if not draws or max(int(x) for x in re.findall(r' buffers=(\d+)',text))>2: raise ValueError('buffer bound exceeded')
    # Tab focus is an intentional additional redraw before Enter logout.
    if not fault and not 3<=max(draws)<=(23 if 'source=enter' in text else 22): raise ValueError('unexpected draw count')
    # All pre-input idle snapshots are collected with exactly one surface draw.
    before=text.split('M3_IDLE_END')[0]
    if re.findall(r'ZUNO_M3 DRAW mono=[\d.]+ count=(\d+)',before) != ['1']:
        raise ValueError('unexpected idle redraws')
    pss_mib=int(re.search(r'M3_PSS_KIB=(\d+)',text)[1])/1024
    if pss_mib>250: raise ValueError('process PSS budget exceeded 250 MiB')
    logouts=re.findall(r'ZUNO_M3 LOGOUT mono=[\d.]+ source=(\w+)',text.split('M3_LOGOUT_CHECK_BEGIN')[0])
    if not fault and len(logouts)!=1: raise ValueError('missing or duplicate logout action')
    return {'frame_seconds':float(frame[1]),'samples':snapshots,'warm_samples':warm,
            'logout_source':logouts[0] if logouts else None,
            'warm_idle_memory_mib':statistics.median(x['ram_mib'] for x in warm) if warm else None,
            'warm_guest_idle_percent':warm_idle,
            'idle_memory_mib':statistics.median(x['ram_mib'] for x in snapshots),
            'configured_minus_available_mib':statistics.median(1024-x['meminfo_kib']['MemAvailable']/1024 for x in snapshots),
            'guest_idle_percent':idle,'surface_draws':max(draws),
            'pss_mib':pss_mib}


def run(arch, image, out, label, fault=False, logout='pointer'):
    if ',' in str(image.resolve()): raise ValueError('QEMU image paths may not contain commas')
    out.mkdir(parents=True,exist_ok=True)
    log=out/f'{arch}-{label}.serial.log'
    result_path=out/f'{arch}-{label}.json'
    if log.exists() or result_path.exists(): raise ValueError('refusing to overwrite evidence')
    subprocess.run([str(REPO/'target/release/zuno'),'verify',str(image)],check=True)
    with tempfile.TemporaryDirectory(prefix='zuno-m3-',dir='/tmp') as tmp:
        qmp_path=Path(tmp)/'qmp.sock'
        qemu='qemu-system-x86_64' if arch=='amd64' else 'qemu-system-aarch64'
        cmd=[qemu,'-accel','tcg','-smp','2','-m','1024','-display','none','-serial','stdio',
             '-qmp',f'unix:{qmp_path},server=on,wait=off','-nic','none','-no-reboot','-snapshot',
             '-machine','q35' if arch=='amd64' else 'virt','-cpu','max' if arch=='amd64' else 'cortex-a72',
             '-vga','none','-device','virtio-gpu-pci','-device','qemu-xhci,id=xhci',
             '-device','usb-kbd,id=kbd','-device','usb-tablet,id=tablet',
             '-drive',f'file={image.resolve()}/rootfs.ext4,format=raw,if=virtio',
             '-kernel',str(image/'vmlinuz'),'-initrd',str(image/'initrd.img'),
             '-append',f'root=/dev/vda rw console={"ttyS0" if arch=="amd64" else "ttyAMA0"} loglevel=4 systemd.show_status=1'+(' zuno.m3=fault' if fault else '')]
        start=time.monotonic(); load_before=os.getloadavg(); qmp=None; process=None
        def wait_for(marker, timeout=180):
            end=time.monotonic()+timeout
            while time.monotonic()<end:
                text=log.read_text(errors='replace').replace('\r','')
                if marker in text: return text
                errors=error_text(text,fault)
                if 'M3_ERROR' in errors or 'ZUNO_M3 ERROR' in errors: raise RuntimeError('guest error; see '+str(log))
                if 'fatal: failed to create compositor backend' in text: raise RuntimeError('compositor startup failed; see '+str(log))
                if process.poll() is not None: raise RuntimeError('QEMU exited early')
                time.sleep(.1)
            raise TimeoutError(marker)
        try:
            with log.open('xb') as output:
                process=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=output,stderr=output)
                deadline=time.monotonic()+15
                while not qmp_path.exists():
                    if time.monotonic()>deadline or process.poll() is not None: raise RuntimeError('QMP not available')
                    time.sleep(.1)
                qmp=QMP(qmp_path)
                wait_for('ZUNO_M3 FRAME')
                host_ready=time.monotonic()-start
                wait_for('M3_IDLE_END',150)
                screenshots={}
                if not fault:
                    for stage in ['before','after']:
                        if stage=='after':
                            qmp.key('spc'); wait_for('source=keyboard selected=1',15)
                            qmp.click(160,360); wait_for('source=pointer selected=0',15)
                            # Repeated real input exercises buffer reuse without animations.
                            for _ in range(19): qmp.key('spc')
                            wait_for(' actions=21',15)
                            wait_for('M3_POST_INPUT_END',60)
                        ppm=out/f'{arch}-{label}-{stage}.ppm'
                        qmp.execute('screendump',{'filename':str(ppm.resolve())})
                        screenshots[stage]=png_from_ppm(ppm,ppm.with_suffix('.png')); ppm.unlink()
                    if screenshots['before']==screenshots['after']: raise ValueError('input did not change visible scanout')
                    if logout=='pointer': qmp.click(900,60)
                    elif logout=='tab-enter': qmp.key('tab'); qmp.key('ret')
                    else: qmp.key('esc')
                wait_for('M3_LOGOUT_CHECK_END',45)
                # QEMU may append its termination message. Hash only the closed,
                # final serial stream, never a still-growing evidence file.
                process.terminate()
                try: process.wait(timeout=5)
                except subprocess.TimeoutExpired: process.kill(); process.wait()
                text=log.read_text(errors='replace').replace('\r','')
                record=validate(text,arch,fault)
                if not fault and record['logout_source']!={'pointer':'pointer','escape':'escape','tab-enter':'enter'}[logout]:
                    raise ValueError('logout input source mismatch')
                record.update(arch=arch,label=label,fault=fault,logout=logout,host_frame_seconds=host_ready,
                              screenshots=screenshots,command=cmd,serial_sha256=hashlib.sha256(log.read_bytes()).hexdigest(),
                              host_loadavg_before=load_before,host_loadavg_after=os.getloadavg(),
                              runner_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                              image_manifest_sha256=hashlib.sha256((image/'SHA256SUMS').read_bytes()).hexdigest())
                result_path.write_text(json.dumps(record,indent=2)+'\n')
                print(json.dumps({k:record[k] for k in ['arch','label','frame_seconds','idle_memory_mib','guest_idle_percent']}),flush=True)
                return record
        finally:
            if qmp: qmp.close()
            if process and process.poll() is None:
                process.terminate()
                try: process.wait(timeout=5)
                except subprocess.TimeoutExpired: process.kill(); process.wait()


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('arch',choices=['amd64','arm64']); p.add_argument('image',type=Path)
    p.add_argument('output',type=Path); p.add_argument('label')
    p.add_argument('--fault',action='store_true'); p.add_argument('--logout',choices=['pointer','escape','tab-enter'],default='pointer')
    a=p.parse_args(); run(a.arch,a.image,a.output,a.label,a.fault,a.logout)
