# Can the panic be reproduced by toggling scheduler static keys? usage: int3.py single|multi SECONDS TAG
import sys;from lab import *
mode,sec,tag,qemu,limit=sys.argv[1],int(sys.argv[2]),sys.argv[3],sys.argv[4],int(sys.argv[5])
k=W/'o/amd64.kernel';k.exists() or k.write_bytes((W/'root/amd64/boot/zuno-vmlinuz').read_bytes())
d=W/f'runs/int3-{tag}';d.mkdir()
cmd=[qemu,'-L','/usr/share/seabios','-L','/usr/share/qemu','-machine','q35','-accel',f'tcg,thread={mode}','-cpu','max','-m','1536','-smp','4','-display','none','-vga','none','-monitor','none','-serial','stdio','-nic','none','-no-reboot','-drive',f'file={W}/rel/amd64/1.3.20.sqfs,format=raw,if=virtio,readonly=on','-kernel',str(k),'-initrd',str(W/'o/amd64.initrd'),'-append','root=/dev/vda ro rootfstype=squashfs console=ttyS0 loglevel=4 panic=1 oops=panic init=/bin/bash']
log=(d/'serial.log').open('wb');p=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=log,stderr=log)
def b():return (d/'serial.log').read_bytes()
t=time.time()
while b'(none):' not in b() and time.time()-t<300 and p.poll() is None:time.sleep(1)
print('reached shell',b'(none):' in b())
if p.poll() is None:p.stdin.write(('''export PATH=/usr/sbin:/usr/bin:/sbin:/bin; mount -t proc proc /proc; mount -t sysfs sys /sys; mount -t tracefs t /sys/kernel/tracing; ls -d /sys/kernel/tracing/events/sched/sched_wakeup
for i in 1 2 3 4 5; do (while :; do sleep 0.001; done) & done
f=/proc/sys/kernel/sched_schedstats; ls $f; n=0; while [ $n -lt '''+str(limit)+''' ]; do echo 1 > $f; echo 0 > $f; n=$((n+1)); [ $((n%50)) = 0 ] && echo TOGGLES=$n; done; echo ALL""_FLIPS_DONE
''').encode())
try:p.stdin.flush()
except BrokenPipeError:pass
t=time.time()
while time.time()-t<sec and p.poll() is None and b'ALL_FLIPS_DONE' not in b():time.sleep(1)
o=b().decode(errors='replace');tg=re.findall(r'TOGGLES=(\d+)',o);print(mode,'seconds',round(time.time()-t),'toggles',tg[-1:],'int3 oops',o.count('Oops: int3'),'panic',o.count('Kernel panic'),'finished','ALL_FLIPS_DONE' in o);i=o.find('Oops:')
if i>0:print(o[i-20:i+1600])
p.kill()
