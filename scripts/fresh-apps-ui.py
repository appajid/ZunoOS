"""Exercise the signed, ordinary desktop on a private copy of a newly installed disk."""
import argparse
import json
import os
from pathlib import Path
import runpy
import signal
import subprocess
import tempfile
import time
from types import SimpleNamespace
from test_desktop import chord, move
from test_graphics import png_from_ppm

scripts = Path(__file__).resolve().parent
host = runpy.run_path(str(scripts / 'fresh-apps-1310-provision.py'))
Guest = host['h']['guest_api']['Guest']
QMP = runpy.run_path(str(scripts / 'run-c3-desktop-r2.py'))['StdioQMP']


def exercise(arch, app, label, parent, phase, *, location=None, workflow=None, expected_slot="A", expected_version="1.3.10", failed_trial=None, update_folder=None, display_size=(1024, 768), memory_mib=None, qa_serial_setup=None, recovery_unlock=False, verify_login_refusal=False, cut_after_workflow=False, home_shutdown=False, screenshot_dir=None, serial_tcg=False, control_root='/private/tmp'):
    os.umask(0o077)
    android = app == 'notepad'
    if app == '7zip' and arch != 'amd64':
        raise ValueError('7-Zip profile requires x86-64')
    bulk_root, report_root = location or (host['bulk'], host['report'])
    bulk = bulk_root / arch
    build = host['h']['build']
    out = report_root / arch / label
    out.mkdir()
    disk = bulk / (label + '.qcow2')
    base = bulk / (parent + '.qcow2')
    if disk.exists() or base.stat().st_mode & 0o222:
        raise ValueError('Require a new disk and read-only parent')
    subprocess.run(['qemu-img', 'create', '-q', '-f', 'qcow2', '-F', 'qcow2', '-b', base, disk], check=True)
    if app == 'mousepad':
        pack = build/'native-linux-app-r1'/arch/'mousepad.squashfs'
        serial = 'zuno-native-editor'
    elif android:
        pack = build/'android-systemui-after-rollback-r1/patched-r2'/arch/'android.squashfs'
        serial = 'zuno-droidprofile'
    else:
        pack = build/'desktop-app-integration-r1/r11/amd64/windows.squashfs'
        serial = 'zuno-winprofile'
    log = out/'boot.log'
    keys = json.loads((scripts.parent/'config/c2-credentials.local.json').read_text())[arch]
    unlock_key = keys['recovery' if recovery_unlock else 'disk']
    # Stage writable UEFI variables and the guest device tree next to the
    # test overlay. Keep the short local FIFO paths for QEMU control only.
    with tempfile.TemporaryDirectory(dir=control_root) as control_dir, \
            tempfile.TemporaryDirectory(dir=bulk) as name:
        tmp = Path(name)
        pipe = Path(control_dir)/'q'
        for ext in ['.in', '.out']:
            os.mkfifo(str(pipe)+ext, 0o600)
        width, height = display_size
        dev = ['-device',f'virtio-gpu-pci,xres={width},yres={height}','-device','qemu-xhci','-device','usb-kbd',
               '-device','usb-tablet','-chardev',f'pipe,id=control,path={pipe}','-mon','chardev=control,mode=control']
        if app != 'desktop':
            dev += ['-drive',f'file={pack},format=raw,if=none,id=pack,readonly=on','-device',f'virtio-blk-pci,drive=pack,serial={serial}']
        if update_folder is not None:
            dev += ['-virtfs', f'local,path={update_folder.resolve()},mount_tag=zuno-updates,security_model=none,readonly=on']
        if arch == 'arm64':
            dtb = tmp/'qemu.dtb'
            runpy.run_path(str(scripts/'prepare-arm64-uefi-rtc-dtb.py'))['prepare_dtb'](dtb)
            dev.extend(['-dtb',str(dtb)])
        if memory_mib is None:
            memory_mib = 4096 if android else 1536
        g = Guest(arch,disk,log,tmp,dev,image_format='qcow2',arm_device_tree=arch=='arm64',
                  prioritize_os_disk=True,memory_mib=memory_mib,vcpus=4 if android else 2,serial_tcg=serial_tcg)
        try:
            if failed_trial:
                trial_slot = {'A': 'B', 'B': 'A'}[expected_slot]
                g.wait(f'ZUNO_M9 GRUB_SELECT slot={trial_slot}',unlock_key)
                g.wait(f'ZUNO_M9 HEALTH_FAILED slot={trial_slot} version={failed_trial} reboot_for_bootloader_fallback=1',unlock_key,timeout=480)
                g.wait('reboot: Restarting system',unlock_key)
            g.wait(f'ZUNO_M9 GRUB_SELECT slot={expected_slot}',unlock_key)
            g.wait(f'ZUNO_M9 HEALTHY slot={expected_slot} version={expected_version}',unlock_key)
            if g.unlock_count != (2 if failed_trial else 1):
                raise RuntimeError('Unexpected unlock count')
            if qa_serial_setup is not None:
                qa_serial_setup(g)
            elif b'debug-shell.service' in log.read_bytes():
                raise RuntimeError('Normal boot validation')
            with open(str(pipe)+'.in','r+b',buffering=0) as wr, open(str(pipe)+'.out','r+b',buffering=0) as rd:
                q = QMP(SimpleNamespace(stdin=wr,stdout=rd))
                if android:
                    args=g.process.args
                    profile = dict(qemu=q.version,arch=arch,accel=args[args.index('-accel')+1],
                                   memory_mib=memory_mib,vcpus=len(q.execute('query-cpus-fast')),
                                   cpu=args[args.index('-cpu')+1],parent=str(base))
                    (out/'qemu-profile.json').write_text(json.dumps(profile,indent=2)+'\n')
                def type_text(value):
                    for c in value:
                        if c.isupper(): chord(q,'shift',c.lower())
                        else: q.key({' ':'spc','.':'dot','-':'minus','_':'shift'}.get(c,c))
                def click(x,y):
                    move(q,0,0)
                    time.sleep(.18)
                    q.click(x,y)
                def snap(label):
                    time.sleep(.7)
                    target = out/(label+'.png')
                    with tempfile.TemporaryDirectory(dir=screenshot_dir or tmp) as staging:
                        ppm = Path(staging)/'view.ppm'
                        q.execute('screendump',{'filename':str(ppm)})
                        png_from_ppm(ppm,target,display_size)
                    result = subprocess.check_output(['tesseract',str(target),'stdout','--psm','11'],stderr=subprocess.DEVNULL,text=True)
                    (out/(label+'.txt')).write_text(result)
                    if workflow is None:
                        print(result,flush=True)
                    return result
                def event(marker,action,timeout=50):
                    g.offset = log.stat().st_size
                    action()
                    g.wait(marker,timeout=timeout)
                def double():
                    move(q,0,0)
                    time.sleep(.18)
                    move(q,100,148)
                    time.sleep(.18)
                    for down in (True,False,True,False):
                        q.execute('input-send-event',{'events':[{'type':'btn','data':{'button':'left','down':down}}]})
                        time.sleep(.08)
                def launch():
                    event('ZUNO_GUIDED APK_ICON' if android else 'ZUNO_GUIDED ICON',
                          lambda:click(735,415) if android else click(248,208))
                    g.wait('ZUNO_APK_LAUNCHED' if android else 'ZUNO_WINDOWS LAUNCH',timeout=1100 if android else 180)
                def install(search=None):
                    event('ZUNO_DESKTOP PAGE id=1',lambda:click(405,719))
                    chord(q,'ctrl','f')
                    type_text(search or ('notepad-3' if android else '7z2606'))
                    g.wait('matches=1')
                    q.key('ret')
                    # Host I/O stalls can split the pair into two single clicks.
                    for attempt in range(3):
                        try:
                            event('ZUNO_GUIDED REVIEW',double,10)
                            break
                        except RuntimeError:
                            recent = log.read_bytes()[g.offset:]
                            if attempt==2 or recent.count(b'ZUNO_GUIDED FILE_CLICK count=1') != 2:
                                raise
                    snap('installer-review')
                    event('ZUNO_GUIDED CONFIRMED',lambda:click(112,260))
                    g.wait('ZUNO_GUIDED INSTALLED',timeout=1100 if android else 300)
                    snap('installed')
                    event('ZUNO_DESKTOP PAGE id=4',lambda:click(112,260))
                def login():
                    if b'GREETER_FRAME' not in log.read_bytes(): g.wait('GREETER_FRAME')
                    time.sleep(.8)
                    if verify_login_refusal:
                        type_text('wrong123')
                        event('AUTH_DENIED',lambda:q.key('ret'))
                        q.key('esc')
                    type_text(keys['login'])
                    event('LOGIN_ACTIVE',lambda:q.key('ret'))
                    g.wait('ZUNO_A22 FADE_IN_COMPLETE',timeout=60)
                def start():
                    login()
                    if phase == 'install': install()
                    else: event('ZUNO_DESKTOP PAGE id=4',lambda:click(613,719))
                    snap('launcher')
                    launch()
                    time.sleep(3)
                    snap('app-open')
                if workflow:
                    login()
                    ui = SimpleNamespace(q=q, guest=g, out=out, snap=snap, event=event,
                                         click=click, type_text=type_text, double=double, install=install, launch=launch)
                    try:
                        workflow(ui)
                        if cut_after_workflow:
                            g.process.kill()
                            if g.process.wait(timeout=30) != -signal.SIGKILL:
                                raise RuntimeError('Expected abrupt QEMU process exit')
                            disk.chmod(0o400)
                            return
                        if home_shutdown or app in ('desktop', 'mousepad'):
                            event('FOCUS page=0 item=5', lambda:q.key('end'))
                            event('ZUNO_DESKTOP PAGE id=5', lambda:q.key('ret'))
                            event('FOCUS page=5 item=0', lambda:q.key('home'))
                            event('FOCUS page=5 item=1', lambda:q.key('right'))
                            event('FOCUS page=5 item=2', lambda:q.key('right'))
                            event('ACTIVATE page=5 item=2', lambda:q.key('ret'))
                            event('FOCUS page=5 item=3', lambda:q.key('right'))
                            q.key('ret')
                        else:
                            chord(q,'alt','tab')
                            time.sleep(1)
                            event('ZUNO_DESKTOP PAGE id=5',lambda:click(666,716))
                            click(481,208)
                            time.sleep(.5)
                            click(143,325)
                        g.wait('reboot: Power down',timeout=180)
                        if g.process.wait(timeout=30):
                            raise RuntimeError('Unclean guest shutdown')
                        disk.chmod(0o400)
                        return
                    except Exception:
                        # Preserve the actual failure when a stopped VM can no longer
                        # answer the optional screenshot request.
                        if g.process.poll() is None:
                            try:
                                snap('checkpoint')
                            except Exception as capture_error:
                                print('Checkpoint unavailable:', capture_error, flush=True)
                        raise
                try: start()
                except Exception as error:
                    print('UI checkpoint:',error,flush=True)
                    snap('checkpoint')
                print('QA INPUT READY',flush=True)
                for line in __import__('sys').stdin:
                    name,*args=line.strip().split()
                    if name == 'snap': snap(args[0])
                    elif name == 'click': click(*map(int,args))
                    elif name == 'key': q.key(args[0])
                    elif name == 'chord': chord(q,*args)
                    elif name == 'text': type_text(' '.join(args))
                    elif name == 'launch': launch()
                    elif name == 'double': double()
                    elif name == 'power': q.execute('system_powerdown')
                    elif name == 'done':
                        g.wait('reboot: Power down',timeout=120)
                        if g.process.wait(timeout=30): raise RuntimeError('unclean exit')
                        disk.chmod(0o400)
                        print('ORDERLY SHUTDOWN',flush=True)
                        return
                    else: raise ValueError('Unknown action')
                    print('OK',name,flush=True)
        finally:
            g.close()
            host['previous']['credentials_absent'](log,keys)

if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('arch',choices=['amd64','arm64'])
    p.add_argument('app',choices=['notepad','7zip'])
    p.add_argument('label')
    p.add_argument('parent')
    p.add_argument('phase',choices=['install','reboot'])
    exercise(**vars(p.parse_args()))
