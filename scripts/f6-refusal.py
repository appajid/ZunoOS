"""Separate refusal branch. Never modify the package or any accepted run."""
from pathlib import Path
import hashlib, json, os, runpy, subprocess, sys, tempfile
from PIL import Image
scripts=Path(__file__).resolve().parent
os.umask(0o077)
bulk=Path('/Volumes/Seagate/ZunoOS-f6-r1')
reports=Path('/Volumes/Macintosh HD2/ZunoOS/build/f6-r1')
if not bulk.parent.is_mount() or not reports.parents[2].is_mount(): raise RuntimeError('missing storage')
tempfile.tempdir=str(bulk)
p=runpy.run_path(str(scripts/'check-1313-pressure.py'))
pressure=p['pressure']
desktop=pressure['session']['desktop']
sha,read,need=p['sha'],p['read'],p['require']
build,attempt=sys.argv[1:]
need(build.isdigit() and attempt.isdigit(),'labels')
folder=bulk/('build-'+build)
files=read(reports/f'build-{build}/artifacts.json')
pack=folder/'artifacts/zuno-fex-wine-1-arm64.squashfs'
pin=files[pack.name]['sha256']
base=folder/'preview.qcow2'
need(sha(pack)==pin and sha(base)==files[base.name]['sha256'],'base identity')
bad=bulk/f'qa-invalid-{attempt}.raw'
with pack.open('rb') as src, bad.open('xb') as dest:
    dest.write(bytes([src.read(1)[0]^1]))
    while buf:=src.read(1024*1024): dest.write(buf)
bad.chmod(0o400)
wrong=sha(bad)
need(wrong!=pin and bad.stat().st_size==pack.stat().st_size,'negative sample')

def vm(arch,disk,log,tmp,args,**kw):
    if stage=='refuse':
        args.extend(['-drive',f'file={bad},format=raw,if=none,id=bad,readonly=on',
                     '-device','virtio-blk-pci,drive=bad,serial=f6-bad'])
    return desktop['Guest'](arch,disk,log,tmp,args,**kw)

def setup(g):
    pressure['restore_boot'](g)
    # After refusal, simulate damage to a stored copy in this disposable guest only.
    cmd=('test "$(cat /sys/block/vdb/serial)" = f6-bad; test ! -e /state/zuno-runtime; '
         'rc=0; /usr/lib/zunoos/fex-runtime install /dev/vdb || rc=$?; '
         'test "$rc" = 65; test -z "$(ls -A /state/zuno-runtime)"; echo F6_IMPORT_CLEAN; '
         'cd /state/zuno-runtime; umask 077; dd if=/dev/vdb of=fex-wine.squashfs bs=1M conv=fsync status=none; '
         f'echo "{wrong}  fex-wine.squashfs" | sha256sum -c -; sync; echo F6_DAMAGED_FIXTURE')
    pressure['check'](g,cmd)

def workflow(ui):
    ui.event('ZUNO_DESKTOP PAGE id=4',lambda:ui.click(613,719))
    need('unavailable' in ui.snap('apps').lower(),'runtime not disabled')
    with Image.open(out/'apps.png') as im:
        colors=im.convert('RGB').crop((193,195,227,227)).getcolors(2000)
        need(sum(n for n,rgb in colors if max(abs(x-y) for x,y in zip(rgb,(36,84,148)))<=2)==0,'icon')
    ui.event('ZUNO_DESKTOP PAGE id=0',lambda:ui.click(353,719))

exercise=desktop['exercise']
exercise.__globals__['Guest']=vm
for stage in ('refuse','damaged'):
    label=stage+'-'+attempt
    out=reports/'arm64'/label
    disk=bulk/'arm64'/(label+'.qcow2')
    exercise('arm64','desktop',label,str(base.with_suffix('')),'reboot',location=(bulk,reports),
             workflow=workflow,expected_version='1.3.16',expected_slot='B',memory_mib=1024,
             qa_serial_setup=setup if stage=='refuse' else None)
    raw=(out/'boot.log').read_text(errors='replace')
    need('ZUNO_FEX_READY' not in raw and 'ZUNO_FEX_IMPORTED' not in raw and 'reboot: Power down' in raw and 'LOGIN_ACTIVE' in raw,'health')
    if stage=='refuse':
        need(all(x in raw for x in ('ZUNO_FEX_IMPORT_REFUSED','F6_IMPORT_CLEAN','F6_DAMAGED_FIXTURE')),'import')
    else:
        need('ZUNO_FEX_REFUSED' in raw and 'debug-shell.service' not in raw,'activation')
    subprocess.run(['qemu-img','check','-q',disk],check=True)
    (out/'result.json').write_text(json.dumps(dict(test=stage,expected=pin,damaged=wrong,disk=sha(disk),parent=base.stem),indent=2))
    print(label,'PASS',flush=True)
    base=disk
need(sha(pack)==pin,'original package')
