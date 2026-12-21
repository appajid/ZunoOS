#!/usr/bin/env python3
"""Real QEMU firmware/GRUB/RAUC update tests; never controls physical storage."""
import argparse,json,subprocess,tempfile,time,hashlib,shutil,socket
from test_desktop import chord
from m110_screenshot import png
from pathlib import Path
from test_graphics import QMP
from storage_paths import require_regular_image
p=argparse.ArgumentParser();p.add_argument('arch',choices=['amd64','arm64']);p.add_argument('case',choices=['baseline','bad-signature','wrong-arch','valid','failed-boot','interrupted']);p.add_argument('label');p.add_argument('--image',type=Path);p.add_argument('--bundle-dir',type=Path);p.add_argument('--cut-pattern',default='60% Copying image to rootfs.1');a=p.parse_args()
repo=Path.cwd();assert shutil.disk_usage(repo).free >= 1024**3,'Need at least 1 GiB host free space for one disposable test';out=repo/'evidence/m10-ab2';image=(a.image or repo/f'build/m10-ab3-{a.arch}/{a.case}.img').resolve();bundles=(a.bundle_dir or repo/f'build/m10-ab3-{a.arch}/bundles').resolve();arm=a.arch=='arm64';logs=[];cut=False
image = require_regular_image(image, repo/f'build/m10-ab3-{a.arch}')
def digest(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
for attempt in range(2 if a.case=='interrupted' else 1):
 log=out/f'{a.label}-{attempt}.serial.log';assert not log.exists();logs.append(log)
 with tempfile.TemporaryDirectory(prefix='zuno-m9-',dir='/tmp') as t:
  sock=Path(t)/'qmp';cmd=['qemu-system-aarch64' if arm else 'qemu-system-x86_64','-machine','virt' if arm else 'q35','-accel','hvf' if arm else 'tcg','-cpu','host' if arm else 'max','-m','1024','-smp','2','-display','none','-serial','stdio','-qmp',f'unix:{sock},server=on,wait=off','-nic','none','-vga','none','-device','virtio-gpu-pci,xres=1024,yres=768','-device','qemu-xhci','-device','usb-kbd','-device','usb-tablet','-drive',f'file={image},format=raw,if=virtio,cache=writeback','-fsdev',f'local,id=bundles,path={bundles},security_model=none,readonly=on','-device','virtio-9p-pci,fsdev=bundles,mount_tag=m9bundles']
  if arm:
   variables=Path(t)/'uefi-vars.fd';subprocess.run(['cp','-c','/opt/homebrew/share/qemu/edk2-arm-vars.fd',str(variables)],check=True)
   cmd+=['-drive','if=pflash,unit=0,format=raw,readonly=on,file=/opt/homebrew/share/qemu/edk2-aarch64-code.fd','-drive',f'if=pflash,unit=1,format=raw,file={variables}']
  cmd+=['-device','virtio-serial-pci','-chardev',f'socket,id=test,path={Path(t)/"test"},server=on,wait=off','-device','virtserialport,chardev=test,name=org.zunoos.test']
  cmd+=['-object','rng-random,id=zuno_entropy,filename=/dev/urandom','-device','virtio-rng-pci,rng=zuno_entropy']
  proc=None;q=None;test=None;gui_done=False
  try:
   with log.open('xb') as f:
    proc=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=f,stderr=f)
    end=time.monotonic()+15
    while not sock.exists():
     if proc.poll() is not None:raise RuntimeError(log.read_text(errors='replace'))
     if time.monotonic()>end:raise TimeoutError('QMP')
     time.sleep(.05)
    q=QMP(sock);test=socket.socket(socket.AF_UNIX);test.connect(str(Path(t)/'test'));end=time.monotonic()+1200;next_status=0
    while proc.poll() is None:
     s=log.read_text(errors='replace')
     if time.monotonic()>=next_status:
      state=q.execute('query-status')['status'];assert state not in ('io-error','internal-error'),'QEMU storage/runtime error: '+state;next_status=time.monotonic()+1
     if 'M10_AB_DESKTOP_READY' in s and not gui_done:
      def wait(marker,timeout=40):
       stop=time.monotonic()+timeout
       while marker not in log.read_text(errors='replace'):
        assert proc.poll() is None and time.monotonic()<stop,marker;time.sleep(.05)
      test.sendall(b'A11Y_HOME\nA11Y_PRIVACY\nNOTIFY\n');wait('M110_A11Y_POLICY_VERIFIED checks=2');wait('M109_CLIENT_CHECKS=52 PASS')
      q.key('f3');wait('open=1');q.key('delete');q.key('esc')
      chord(q,'ctrl','2');wait('role=settings width=800 height=680 maximized=0 activated=1');test.sendall(b'A11Y_SETTINGS\n');wait('M110_A11Y_GUI_VERIFIED mode=settings');q.key('o');wait('FOCUS_ENTER')
      wait('role=picker width=800 height=680 maximized=0 activated=1');time.sleep(.3);q.key('ret');wait('ZUNO_M5 FILE_READ');wait('readonly=1 fd_closed=1');wait('OUTSIDE_DENIED path=/var/lib/zuno-documents/private.txt')
      # The trusted picker may return focus to the launcher; close Settings explicitly.
      chord(q,'ctrl','2');time.sleep(.3);q.key('esc');time.sleep(.3)
      chord(q,'meta_l','l');wait('LOCK_MAPPED')
      for c in 'ZunoTest42':
       if c.isupper():chord(q,'shift',c.lower())
       else:q.key(c)
      q.key('ret');wait('AUTH_SUCCESS');wait('UNLOCKED');time.sleep(1)
      q.key('esc');q.click(342,740);wait('ZUNO_DESKTOP PAGE id=1')
      def type_text(value):
       for ch in value:
        if ch.isupper():chord(q,'shift',ch.lower())
        else:q.key('spc' if ch==' ' else 'dot' if ch=='.' else 'minus' if ch=='-' else ch)
      chord(q,'ctrl','n');type_text('ab-note.txt');q.key('tab');type_text('Signed desktop document');chord(q,'ctrl','s');wait('FILE_ACTION kind=5 ok=1')
      chord(q,'ctrl','n');type_text('ab-trash.txt');q.key('tab');type_text('Temporary note');chord(q,'ctrl','s')
      stop=time.monotonic()+40
      while log.read_text(errors='replace').count('FILE_ACTION kind=5 ok=1')<2:assert time.monotonic()<stop;time.sleep(.05)
      q.key('tab');chord(q,'ctrl','f');type_text('AB-TRASH');q.key('ret');q.key('delete');wait('FILE_ACTION kind=4 ok=1')
      shot=out/f'{a.label}-signed-desktop.ppm';q.execute('screendump',{'filename':str(shot.resolve())});png(shot,shot.with_suffix('.png'),(1024,768));shot.unlink()
      gui_done=True;test.sendall(b'POWEROFF\n')
     if a.case=='interrupted' and attempt==0 and a.cut_pattern in s:
      q.execute('stop');q.execute('quit');cut=True;break
     if 'ZUNO_M9 NO_BOOTABLE_SLOT' in s:raise RuntimeError('no bootable slot: '+str(log))
     if 'grub rescue>' in s:raise RuntimeError('GRUB rescue: '+str(log))
     if 'You are in emergency mode' in s:raise RuntimeError('guest emergency mode: '+str(log))
     if 'zuno-m9-test.service: start operation timed out' in s:raise RuntimeError('fixture test-service timeout: '+str(log))
     if 'ZUNO_M9_TEST FAIL_' in s:raise RuntimeError('guest test failure: '+str(log))
     if time.monotonic()>end:raise TimeoutError('M9 guest: '+str(log))
     time.sleep(.02)
    proc.wait(timeout=30)
   if a.case=='interrupted' and attempt==0:
    assert cut,'No injected power loss observed'
   else:
    assert proc.returncode==0,'unclean hypervisor exit'
    assert f'PASS case={a.case}' in log.read_text(errors='replace'),'No guest pass marker'
    if a.case=='valid':assert gui_done,'No integrated desktop check'
  finally:
   if proc and proc.poll() is None and test and gui_done:
    try:test.sendall(b'POWEROFF\n');proc.wait(timeout=30)
    except (OSError,subprocess.TimeoutExpired):pass
   if test:test.close()
   if q:q.close()
   if proc and proc.poll() is None:proc.kill();proc.wait()
result={'result':'guest_passed_pending_independent_disk_audit','scope':'QEMU test storage, not physical hardware','arch':a.arch,'case':a.case,'power_cut_injected':cut,'disk':str(image),'serial_sha256':{p.name:digest(p) for p in logs},'command':cmd,'runner_sha256':digest(Path(__file__)),'signed_native_gui':gui_done}
(out/(a.label+'.json')).write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({'arch':a.arch,'case':a.case,'result':'guest-passed'}))
