"""Exercise the actual shell report parser against observed rescue output."""
from pathlib import Path
import subprocess,sys
root=Path(sys.argv[3]) if len(sys.argv)>3 else Path('build/f17-isolated-r1')
guard=(Path('config/installer/rescue-root-check.sh')).read_text()
preamble='zuno_rescue_stop(){ echo "$1"; exit 5; }\n'
parser=guard[guard.index('zuno_rescue_check()'):guard.index('    [ -b ')]
parser+=guard[guard.index('    # A read-only'):guard.index('    echo "ZUNO_RESCUE_FS VERIFIED')]
parser=preamble+parser.replace('/run/zuno-rescue-fsck.log','/dev/stdin')+'}\nzuno_rescue_check x\n'
for arch in ('amd64','arm64'):
    r=root/arch/('variants-'+sys.argv[1 if arch=='amd64' else 2])
    clean=(r/'good-1/boot.log').read_text(errors='replace')
    clean=clean[clean.index('e2fsck 1.'):clean.index('ZUNO_RESCUE_FS VERIFIED')]
    damaged=(r/'damaged-1/boot.log').read_text(errors='replace')
    damaged=damaged[damaged.index('e2fsck 1.'):damaged.index('ZUNO_RESCUE_FS REFUSED')]
    probes={'clean':clean,'damaged':damaged,'empty':'','missing summary':clean.split('C2ROOT:')[0],
        'no label':clean.replace('C2ROOT:', 'WRONG:'),'unexpected warning':clean+'Warning: skipped journal\n',
        'read error':clean.replace('Pass 2:', 'I/O error\nPass 2:'),
        'duplicate':clean+clean, 'truncated':clean.split('Pass 4:')[0]}
    for n in range(1,6):
        probes['omit pass '+str(n)]=''.join(line for line in clean.splitlines(True) if not line.startswith(f'Pass {n}:'))
    for name,data in probes.items():
        rc=subprocess.run(['/bin/sh','-c',parser],input=data,text=True,capture_output=True)
        if rc.returncode!=(0 if name=='clean' else 5):raise ValueError((arch,name,rc.returncode,rc.stderr))
    print(arch,len(probes),'transcript checks passed')
