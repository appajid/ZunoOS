#!/usr/bin/env python3
"""Real firmware -> GRUB -> encrypted state -> native desktop -> signed update."""
import sys,json,subprocess,tempfile,time,socket,hashlib
from pathlib import Path
from test_graphics import QMP
from test_desktop import chord
from m110_screenshot import png
arch,case=sys.argv[1:];assert arch in ['arm64','amd64'] and case in ['user','recovery','wrong','update','badboot'];arm=arch=='arm64';D=Path('build/m12-unlock-order-diagnostic2-arm64').resolve();E=Path('evidence/m12/unlock-order-diagnostic2');image=D/(case+'.img');assert not image.exists();subprocess.run(['cp','-c',str(D/'installed.img'),str(image)],check=True)
USER='M12UserUnlockPassword';RECOVERY='M12RecoveryFixtureOnly256bits-0123456789abcdef0123456789abcdef';LOGIN='M12LoginPassword42'
log=E/f'{arch}-{case}.serial.log';assert not log.exists();checks=[]
with tempfile.TemporaryDirectory(prefix='zuno-m12-boot-') as t:
 t=Path(t);cmd=['qemu-system-aarch64' if arm else 'qemu-system-x86_64','-machine','virt' if arm else 'q35','-accel','hvf' if arm else 'tcg','-cpu','host' if arm else 'max','-m','1024','-smp','2','-display','none','-serial','stdio','-qmp',f'unix:{t}/qmp,server=on,wait=off','-nic','none','-vga','none','-device','virtio-gpu-pci,xres=1024,yres=768','-device','qemu-xhci','-device','usb-kbd','-device','usb-tablet','-drive',f'file={image},format=raw,if=virtio,cache=writeback','-fsdev',f'local,id=bundles,path={D}/bundles,security_model=none,readonly=on','-device','virtio-9p-pci,fsdev=bundles,mount_tag=m9bundles','-device','virtio-serial-pci','-chardev',f'socket,id=test,path={t}/test,server=on,wait=off','-device','virtserialport,chardev=test,name=org.zunoos.test','-object','rng-random,id=rng,filename=/dev/urandom','-device','virtio-rng-pci,rng=rng']
 cmd+=['-kernel',str(D/'vmlinuz'),'-initrd',str(D/'initrd.img'),'-append','root=/dev/vda4 ro rootfstype=squashfs rauc.slot=A zuno.m9=1 zuno.m12=1 console=ttyAMA0 loglevel=4 panic=3 systemd.gpt_auto=0']
 p=q=port=None;sent=0;next_query=0;agent_seen=0;final=False;stage=False;gui=False
 def text():return log.read_text(errors='replace')
 def send(s):port.sendall((s+'\n').encode())
 def wait(marker,seconds=60):
  end=time.monotonic()+seconds
  while marker not in text():assert p.poll() is None and time.monotonic()<end,marker;time.sleep(.1)
 try:
  with log.open('xb') as f:
   p=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=f,stderr=f);end=time.monotonic()+30
   while not (t/'qmp').exists():assert p.poll() is None and time.monotonic()<end;time.sleep(.1)
   q=QMP(t/'qmp');port=socket.socket(socket.AF_UNIX);port.connect(str(t/'test'));end=time.monotonic()+1200
   while p.poll() is None:
    s=text();assert time.monotonic()<end,'boot workflow deadline'
    if time.monotonic()>next_query:assert q.execute('query-status')['status'] not in ['io-error','internal-error'];next_query=time.monotonic()+1
    prompts=s.count('Enter passphrase for ')
    if prompts>sent:
     key='M12WrongUnlockPassword' if case=='wrong' else RECOVERY if case=='recovery' else USER
     time.sleep(.3)
     for ch in key+'\n':p.stdin.write(ch.encode());p.stdin.flush();time.sleep(.05)
     sent+=1;checks.append('credential supplied without logging')
    count=s.count('M12_AGENT_READY')
    if count>agent_seen:
     agent_seen=count
     if case in ['update','badboot'] and not stage:
      send('UPDATE' if case=='update' else 'BADBOOT');stage=True;checks.append('signed candidate staged')
     else:
      time.sleep(60 if case=='user' else 10);send('CHECK');wait('M12_CHECK_END',120)
      if case=='user':
       for repeat in range(2):
        before=text().count('M12_CHECK_END');send('CHECK');stop=time.monotonic()+120
        while text().count('M12_CHECK_END')<=before:assert p.poll() is None and time.monotonic()<stop;time.sleep(.1)
      checks.append('encrypted state/private file/identity verified')
      if case=='update':assert 'slot=B' in text() and 'v2' in text();checks.append('candidate B v2 booted')
      if case=='badboot':assert text().count('GRUB_SELECT slot=A')>=2 and 'GRUB_SELECT slot=B' in text();checks.append('failed B returned to A')
      # New provisioned login password must unlock actual native PAM lock.
      chord(q,'meta_l','l');wait('LOCK_MAPPED')
      for c in LOGIN:
       if c.isupper():chord(q,'shift',c.lower())
       else:q.key(c)
      q.key('ret');wait('AUTH_SUCCESS');wait('UNLOCKED');checks.append('provisioned PAM password verified')
      shot=E/f'{arch}-{case}.ppm';q.execute('screendump',{'filename':str(shot.resolve())});png(shot,shot.with_suffix('.png'),(1024,768));shot.unlink();send('POWEROFF');final=True
    if 'You are in emergency mode' in s or 'grub rescue>' in s:raise RuntimeError('boot emergency')
    time.sleep(.1)
   assert p.returncode==0
  s=text()
  if case=='wrong':assert 'M12_UNLOCK_FAILED_NO_DESKTOP' in s and 'M12_AGENT_READY' not in s and sent==3;checks.append('three wrong keys denied without desktop')
  else:assert final and 'M12_ENCRYPTED_STATE_UNLOCKED' in s
  (E/f'{arch}-{case}.json').write_text(json.dumps({'result':'verified','arch':arch,'case':case,'checks':checks,'unlock_prompts':sent,'command':cmd,'serial_sha256':hashlib.sha256(log.read_bytes()).hexdigest(),'physical_arm64':'pending'},indent=2)+'\n')
 finally:
  if p and p.poll() is None:
   try:
    if port:send('POWEROFF');p.wait(timeout=30)
   except (OSError,subprocess.TimeoutExpired):pass
   if p.poll() is None:p.kill();p.wait()
  if port:port.close()
  if q:q.close()
print('M12_BOOT_WORKFLOW_PASS',arch,case)
