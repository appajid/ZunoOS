# Add only a serial debug shell to a disposable child's kernel command line. Exact system bytes are untouched.
import sys;from lab import *
def debug(img,extra=''):
    raw=W/(Path(img).stem+'.dbg');p=subprocess.Popen(['qemu-storage-daemon','--version'],stdout=subprocess.DEVNULL);p.wait()
    subprocess.run(['qemu-img','dd','-f','qcow2','-O','raw','bs=1M','skip=130','count=194',f'if={img}',f'of={raw}'],check=True)
    m=W/(Path(img).stem+'.m');m.mkdir(exist_ok=True);subprocess.run(['truncate','-s','64M',raw],check=True);subprocess.run(['mount','-o','loop',raw,m],check=True)
    c=m/'grub/grub.cfg';s=c.read_text();s=re.sub(r'panic=3.*','panic=3 systemd.debug_shell=hvc1 %s'%extra,s);c.write_text(s)
    subprocess.run(['umount',m],check=True)
    put(img,raw,130<<20)
def put(img,raw,off):
    subprocess.run(['qemu-io','-f','qcow2','-c',f'write -q -s {raw} {off} {os.path.getsize(raw)}',str(img)],check=True)
def get(img,off,n,out):
    subprocess.run(['qemu-img','dd','-f','qcow2','-O','raw','bs=1M',f'skip={off>>20}',f'count={(off+n)>>20}',f'if={img}',f'of={out}'],check=True)
