import json,os,shutil,socket,subprocess,time,hashlib,re
from pathlib import Path
W=Path(os.environ['ZUNO_LAB']).resolve();CON={'amd64':'ttyS0','arm64':'ttyAMA0'}
DISK='throwaway disk key 1';REC='throwaway recovery 2';PW='Throwaway-Login-3'
class G:
    def __init__(s,arch,name,drives,kernel=None,mem=1536,ga=True,extra=(),rtc=None):
        s.arch=arch;s.dir=W/'runs'/name;s.dir.mkdir(parents=True,exist_ok=False);s.log=s.dir/'serial.log';s.pos=0;s.unl=0
        arm=arch=='arm64'
        a=['qemu-system-aarch64' if arm else 'qemu-system-x86_64','-machine','virt' if arm else 'q35','-accel','tcg,thread=multi','-cpu','cortex-a76' if arm else 'max','-m',str(mem),'-smp','2','-display','none','-monitor','none','-serial','stdio','-nic','none',
           '-qmp',f'unix:{s.dir}/q,server=on,wait=off','-object','rng-random,id=r,filename=/dev/urandom','-device','virtio-rng-pci,rng=r']
        if ga:a+=['-vga','none','-device','virtio-gpu-pci,xres=1024,yres=768','-device','qemu-xhci','-device','usb-kbd','-device','usb-tablet']
        for i,(p,fmt,ro) in enumerate(drives):a+=['-drive',f'file={p},format={fmt},if=none,id=d{i},cache=unsafe'+(',readonly=on' if ro else ''),'-device',f'virtio-blk-pci,drive=d{i}'+(',bootindex=1' if i==0 else '')]
        if arm and not kernel:
            shutil.copy('/usr/share/AAVMF/AAVMF_VARS.fd',s.dir/'v.fd');a+=['-drive','if=pflash,unit=0,format=raw,readonly=on,file=/usr/share/AAVMF/AAVMF_CODE.no-secboot.fd','-drive',f'if=pflash,unit=1,format=raw,file={s.dir}/v.fd']
        if kernel:a+=['-kernel',str(kernel[0]),'-initrd',str(kernel[1]),'-append',kernel[2]]
        s.con=ga
        if ga:a+=['-device','virtio-serial-pci','-chardev','null,id=c0','-device','virtconsole,chardev=c0','-chardev',f'socket,id=c1,path={s.dir}/sh,server=on,wait=off','-device','virtconsole,chardev=c1']
        if rtc:a+=['-rtc',f'base={rtc}']
        s.p=subprocess.Popen(a+list(extra),stdin=subprocess.PIPE,stdout=s.log.open('wb'),stderr=subprocess.STDOUT);s.t0=time.time()
    def raw(s):return s.log.read_bytes()
    def send(s,t):s.p.stdin.write(t.encode()+b'\n');s.p.stdin.flush()
    def wait(s,mark,timeout=420,key=None,fail=()):
        marks=[mark] if isinstance(mark,str) else mark;end=time.time()+timeout
        while time.time()<end:
            b=s.raw()
            n=b.count(b'Enter passphrase for ')
            if key and n>s.unl:s.unl=n;time.sleep(.5);s.send(key)
            for f in fail:
                if f.encode() in b[s.pos:]:raise RuntimeError(f'saw {f}\n'+s.tail())
            hits=[(b.find(m.encode(),s.pos),m) for m in marks];hits=[h for h in hits if h[0]>=0]
            if hits:
                i,m=min(hits);s.pos=i+len(m);return m
            if s.p.poll() is not None:raise RuntimeError(f'qemu ended waiting for {marks}\n'+s.tail())
            time.sleep(.2)
        raise RuntimeError(f'timeout waiting for {marks}\n'+s.tail())
    def tail(s,n=3000):return s.raw()[-n:].decode(errors='replace')
    def sh(s,cmd,timeout=300):
        s.k=getattr(s,'k',0)+1;tag=f'RC_{s.k}_'
        if not s.con:
            s.send(f"{{ {cmd}\n}}; echo \"RC\"_{s.k}_$?_");start=s.pos
            s.wait(tag,timeout);time.sleep(.3);b=s.raw();j=b.index(b'_',s.pos);rc=int(b[s.pos:j]);out=b[start:s.pos-len(tag)].decode(errors='replace');s.pos=j
            return rc,out.replace('\r','')
        if not hasattr(s,'so'):
            s.so=socket.socket(socket.AF_UNIX);s.so.connect(str(s.dir/'sh'));s.so.settimeout(1);s.so.sendall(b"stty -echo -onlcr cols 200; bind 'set enable-bracketed-paste off'; export PS1= PS2=\n");time.sleep(3)
        s.so.sendall(f"{{ {cmd}\n}} 2>&1; echo \"RC\"_{s.k}_$?_\n".encode());b=b'';end=time.time()+timeout
        while time.time()<end:
            try:b+=s.so.recv(65536)
            except TimeoutError:pass
            m=re.search(tag.encode()+rb'(\d+)_',b)
            if m:return int(m[1]),b[:m.start()].decode(errors='replace').replace('\r','')
            if s.p.poll() is not None:raise RuntimeError('guest ended during: '+cmd+b[-800:].decode(errors='replace'))
        raise RuntimeError('command timeout: '+cmd+b[-1500:].decode(errors='replace'))
    def qmp(s,c,**a):
        k=socket.socket(socket.AF_UNIX);k.connect(str(s.dir/'q'));f=k.makefile('rw');f.readline()
        for m in({'execute':'qmp_capabilities'},{'execute':c,'arguments':a}):
            f.write(json.dumps(m)+'\n');f.flush()
            while True:
                r=json.loads(f.readline())
                if 'return' in r or 'error' in r:break
        k.close();return r
    def shot(s,n):
        p=s.dir/(n+'.png');s.qmp('screendump',filename=str(p),format='png');time.sleep(.5);return p
    def kill(s):s.p.kill();s.p.wait()
    def off(s,cmd='systemctl poweroff',t=240):
        s.sh('sync');s.so.sendall(cmd.encode()+b'\n');s.p.wait(timeout=t)
def child(parent,dest,fmt='qcow2'):
    subprocess.run(['qemu-img','create','-q','-f','qcow2','-F',fmt,'-b',str(parent),str(dest)],check=True);return dest
