#!/usr/bin/env python3
"""M4 full-stack tests through guest USB input, D-Bus and actual service faults."""
import argparse,hashlib,json,os,re,statistics,subprocess,tempfile,time
from pathlib import Path
from test_graphics import REPO,QMP,png_from_ppm,samples


def normalize(raw):
    return '\n'.join(re.split(r'(?:boot-evidence|weston|zuno-settings|ipc-check)\[\d+\]: ',line,maxsplit=1)[-1] for line in raw.replace('\r','').splitlines())


def validate(raw,arch):
    text=normalize(raw); ui=text.split('M4_LOGOUT_CHECK_BEGIN')[0]
    expected={'arm64':'aarch64','amd64':'x86_64'}[arch]
    if f'M4_GUEST arch={expected}' not in text or 'zunoos-root: clean' not in text or 'fsck not present' in text: raise ValueError('identity/filesystem check')
    for bad in ['M4_ERROR','M4_CHECK_ERROR','ZUNO_M4 ERROR','Fontconfig error:','Kernel panic']:
        if bad in text: raise ValueError('guest failure: '+bad)
    for prefix in ['M4','M4_FINAL']:
        m=re.search(prefix+r'_FAILED_UNITS_BEGIN\s*(.*?)'+prefix+r'_FAILED_UNITS_END',text,re.S)
        if not m or m[1].strip(): raise ValueError('failed system units')
    phases={}; idle={}
    for phase,settle in [('M4',59.9),('M4_WARM',9.9),('M4_RECOVERY',9.9)]:
        phases[phase],idle[phase]=samples(text,phase,settle)
        if idle[phase]<95: raise ValueError('CPU idle below 95 percent')
        if max(s['ram_mib'] for s in phases[phase])>500: raise ValueError('RAM budget exceeded')
    memory={phase:statistics.median(s['ram_mib'] for s in values) for phase,values in phases.items()}
    if max(memory.values())-memory['M4']>16: raise ValueError('warm/recovery growth exceeds 16 MiB')
    processes={}
    for phase,role,pid,body in re.findall(r'M4_PROCESS phase=(\w+) role=([\w-]+) pid=(\d+)\n(.*?)M4_PROCESS_END',text,re.S):
        uid=int(re.search(r'^Uid:\s+(\d+)',body,re.M)[1]); threads=int(re.search(r'^Threads:\s+(\d+)',body,re.M)[1]); pss=int(re.search(r'^Pss:\s+(\d+)',body,re.M)[1])
        if uid==0 or threads!=1: raise ValueError('root or multithreaded app/service/compositor')
        if (phase,role) in processes: raise ValueError('duplicate process evidence')
        processes[phase,role]=dict(pid=int(pid),uid=uid,threads=threads,pss_kib=pss)
    for phase in ['idle','warm','recovery']:
        for role in ['zuno-platform','zuno-settings','weston']:
            if (phase,role) not in processes: raise ValueError('missing process evidence')
        if processes[phase,'zuno-platform']['uid']==processes[phase,'zuno-settings']['uid']: raise ValueError('missing user separation')
        if processes[phase,'zuno-platform']['pss_kib']>8192: raise ValueError('service exceeds 8 MiB PSS')
    if len({processes[p,'zuno-settings']['pid'] for p in ['idle','warm','recovery']})!=1: raise ValueError('app restarted during service failure')
    if processes['idle','zuno-platform']['pid']!=processes['warm','zuno-platform']['pid'] or processes['warm','zuno-platform']['pid']==processes['recovery','zuno-platform']['pid']: raise ValueError('service restart PID proof')
    pre=int(re.search(r'M4_SERVICE_PRE_STRESS_PSS_KIB=(\d+)',text)[1]); post=int(re.search(r'M4_SERVICE_POST_STRESS_PSS_KIB=(\d+)',text)[1])
    if post-pre>2048: raise ValueError('service stress growth exceeds 2 MiB')
    required={'version','introspection','write-read','stale-revision','stale-instance','idempotent','wrong-type','extra-argument','missing-arguments','unknown-method','wrong-interface-version','wrong-object','negative-state-integrity','restore','name-ownership-denied','roundtrips','unauthorized-call','unique-name-bypass-denied'}
    checks=set(re.findall(r'M4_CHECK name=([\w-]+) ok=1',text))
    if checks!=required: raise ValueError('protocol/authorization checks incomplete')
    identities={mode:int(uid) for mode,uid in re.findall(r'M4_CHECKS_PASS mode=(basic|denied) uid=(\d+)',text)}
    if set(identities)!={'basic','denied'} or not all(identities.values()) or identities['basic']==identities['denied']: raise ValueError('negative client UID proof')
    if identities['basic']!=processes['idle','zuno-settings']['uid'] or identities['denied'] in {processes['idle','zuno-settings']['uid'],processes['idle','zuno-platform']['uid']}: raise ValueError('caller roles do not match process identities')
    latency=[(int(i),int(v)) for i,v in re.findall(r'M4_LATENCY n=(\d+) us=(\d+)',text)]
    if [i for i,_ in latency]!=list(range(1,1001)): raise ValueError('latency sample sequence incomplete')
    values=sorted(v for _,v in latency)
    if values[949]>50000: raise ValueError('p95 IPC latency exceeds 50 ms')
    claimed=re.search(r'count=1000 p50_us=(\d+) p95_us=(\d+) max_us=(\d+)',text)
    if not claimed or tuple(map(int,claimed.groups()))!=(values[499],values[949],values[-1]): raise ValueError('latency summary mismatch')
    applied=[tuple(map(int,m)) for m in re.findall(r'ZUNO_M4 IPC_APPLIED mono=[\d.]+ epoch=(\d+) revision=(\d+) reduced_motion=(\d+) commits=(\d+)',ui)]
    if [m[3] for m in applied]!=list(range(1,23)): raise ValueError('GUI commit sequence incomplete')
    epoch=applied[0][0]
    for index,(instance,revision,value,count) in enumerate(applied[:21],1):
        if (instance,revision,value,count)!=(epoch,index+2,index%2,index): raise ValueError('GUI/service state diverged')
    if applied[-1][0]==epoch or applied[-1][1:]!=(1,1,22): raise ValueError('restart epoch was not reconciled')
    final=re.search(r'M4_STATE epoch=(\d+) revision=1 reduced_motion=1',text)
    if not final or int(final[1])!=applied[-1][0]: raise ValueError('independent final service read disagrees')
    if not re.search(rf'IPC_READY mono=[\d.]+ epoch={epoch} revision=24 reduced_motion=0 commits=21',ui): raise ValueError('timed-out write not reconciled')
    for error in ['org.zunoos.Platform1.Error.Conflict','org.zunoos.Platform1.Error.StaleInstance']:
        if 'code='+error not in ui: raise ValueError('missing GUI stale-write handling')
    allowed={'org.zunoos.Platform1.Error.Conflict','org.zunoos.Platform1.Error.StaleInstance','org.freedesktop.DBus.Error.Timeout','org.freedesktop.DBus.Error.NoReply'}
    if not set(re.findall(r'IPC_UNAVAILABLE mono=[\d.]+ code=(\S+)',ui))<=allowed: raise ValueError('unexpected IPC error')
    pause=re.search(r'M4_FAULT_PAUSED.*?M4_FAULT_RESUMED',ui,re.S)
    if not pause or not re.search(r'FOCUS mono=[\d.]+ pending=1',pause[0]) or not re.search(r'DRAW mono=[\d.]+[^\n]+ pending=1',pause[0]): raise ValueError('UI blocked while service paused')
    if not re.search(r'code=org.freedesktop.DBus.Error.(Timeout|NoReply)',pause[0]): raise ValueError('no bounded timeout')
    if 'NRestarts=1' not in text or 'M4_FAULT_RESTARTED' not in text: raise ValueError('restart proof missing')
    teardown=re.search(r'M4_LOGOUT_CHECK_BEGIN(.*?)M4_LOGOUT_CHECK_END',text,re.S)
    if not teardown or any(m not in teardown[1] for m in ['ActiveState=inactive','Result=success','ExecMainStatus=0']): raise ValueError('unclean logout')
    logout=re.findall(r'ZUNO_M4 LOGOUT mono=[\d.]+ source=(\w+)',ui)
    if len(logout)!=1 or 'ZUNO_M4 EXIT' not in ui: raise ValueError('missing client teardown')
    if max(map(int,re.findall(r' buffers=(\d+)',ui)))>2: raise ValueError('surface buffer growth')
    ready=float(re.search(r'M4_READY uptime=([\d.]+)',text)[1]); frame=float(re.search(r'ZUNO_M4 FRAME mono=([\d.]+)',ui)[1])
    if not 0<frame<=ready+.1: raise ValueError('frame ordering')
    for values_phase in phases.values():
        lo,hi=values_phase[0]['uptime'],values_phase[-1]['uptime']
        if any(lo<=float(t)<=hi for t in re.findall(r'ZUNO_M4 DRAW mono=([\d.]+)',ui)): raise ValueError('unexpected idle redraw')
    totals={p:int(n)/1024 for p,n in re.findall(r'M4_TOTAL_PSS phase=(\w+) kib=(\d+)',text)}
    if set(totals)!={'idle','warm','recovery'} or max(totals.values())>250: raise ValueError('process PSS budget')
    return dict(frame_seconds=frame,logout_source=logout[0],samples=phases,memory_mib=memory,cpu_idle_percent=idle,
        process_pss_mib=totals,processes={f'{p}:{r}':v for (p,r),v in processes.items()},
        service_stress_growth_kib=post-pre,latency_us=dict(p50=values[499],p95=values[949],max=values[-1]),
        initial_epoch=epoch,restarted_epoch=applied[-1][0],verified_checks=sorted(checks),gui_commits=22)


def fast_keys(qmp,*names):
    for name in names:
        for down in [True,False]: qmp.execute('input-send-event',{'events':[{'type':'key','data':{'down':down,'key':{'type':'qcode','data':name}}}]})


def run(arch,image,out,label,logout='pointer'):
    out.mkdir(parents=True,exist_ok=True); log=out/f'{arch}-{label}.serial.log'; result=out/f'{arch}-{label}.json'
    if log.exists() or result.exists() or ',' in str(image.resolve()): raise ValueError('unsafe path or existing evidence')
    subprocess.run([str(REPO/'target/release/zuno'),'verify',str(image)],check=True)
    with tempfile.TemporaryDirectory(prefix='zuno-m4-',dir='/tmp') as tmp:
        sock=Path(tmp)/'qmp.sock'
        cmd=['qemu-system-x86_64' if arch=='amd64' else 'qemu-system-aarch64','-accel','tcg','-smp','2','-m','1024','-display','none','-serial','stdio','-qmp',f'unix:{sock},server=on,wait=off','-nic','none','-no-reboot','-snapshot',
             '-machine','q35' if arch=='amd64' else 'virt','-cpu','max' if arch=='amd64' else 'cortex-a72','-vga','none','-device','virtio-gpu-pci','-device','qemu-xhci,id=xhci','-device','usb-kbd,id=kbd','-device','usb-tablet,id=tablet',
             '-drive',f'file={image.resolve()}/rootfs.ext4,format=raw,if=virtio','-kernel',str(image/'vmlinuz'),'-initrd',str(image/'initrd.img'),'-append',f'root=/dev/vda rw console={"ttyS0" if arch=="amd64" else "ttyAMA0"} loglevel=4 systemd.show_status=1 zuno.m4=verify']
        process=None; qmp=None; start=time.monotonic(); load=os.getloadavg()
        runner_hash=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
        def wait(marker,timeout=180):
            deadline=time.monotonic()+timeout
            while time.monotonic()<deadline:
                text=log.read_text(errors='replace').replace('\r','')
                if marker in text: return text
                if any(e in text for e in ['M4_ERROR','M4_CHECK_ERROR','ZUNO_M4 ERROR','fatal: failed']): raise RuntimeError('guest failed: '+str(log))
                if process.poll() is not None: raise RuntimeError('QEMU exited early')
                time.sleep(.05)
            raise TimeoutError(marker)
        def shot(stage):
            ppm=out/f'{arch}-{label}-{stage}.ppm'
            qmp.execute('screendump',{'filename':str(ppm.resolve())})
            digest=png_from_ppm(ppm,ppm.with_suffix('.png')); ppm.unlink(); return digest
        try:
            with log.open('xb') as output:
                process=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=output,stderr=output)
                end=time.monotonic()+15
                while not sock.exists():
                    if time.monotonic()>end or process.poll() is not None: raise RuntimeError('QMP unavailable')
                    time.sleep(.05)
                qmp=QMP(sock)
                wait('ZUNO_M4 FRAME'); host_frame=time.monotonic()-start
                wait('M4_INPUT_BEGIN',180)
                qmp.key('spc'); wait('revision=2 reduced_motion=0 commits=0',15)
                screenshots={'before':shot('before')}
                qmp.key('spc'); wait('commits=1',15)
                qmp.click(160,360); wait('commits=2',15)
                for number in range(3,22): qmp.key('spc'); wait(f'commits={number}\n',15)
                wait('M4_POST_INPUT_END',60); screenshots['after']=shot('after')
                wait('M4_FAULT_PAUSED',10); fast_keys(qmp,'spc','tab')
                wait('M4_FAULT_RESUMED',15)
                fast_keys(qmp,'tab','spc'); wait('revision=24 reduced_motion=0 commits=21',15)
                wait('M4_FAULT_RESTARTED',15)
                qmp.key('spc'); wait('revision=0 reduced_motion=0 commits=21',15)
                qmp.key('spc'); wait('revision=1 reduced_motion=1 commits=22',15)
                wait('M4_RECOVERY_END',60); screenshots['recovery']=shot('recovery')
                if logout=='pointer': qmp.click(900,60)
                elif logout=='tab-enter': qmp.key('tab'); qmp.key('ret')
                else: qmp.key('esc')
                wait('M4_LOGOUT_CHECK_END',30)
                process.terminate()
                try: process.wait(timeout=5)
                except subprocess.TimeoutExpired: process.kill(); process.wait()
                row=validate(log.read_text(),arch)
                if row['logout_source']!={'pointer':'pointer','escape':'escape','tab-enter':'enter'}[logout]: raise ValueError('wrong logout method')
                row.update(arch=arch,label=label,logout=logout,host_frame_seconds=host_frame,host_loadavg_before=load,host_loadavg_after=os.getloadavg(),screenshots=screenshots,command=cmd,
                    serial_sha256=hashlib.sha256(log.read_bytes()).hexdigest(),runner_sha256=runner_hash,image_manifest_sha256=hashlib.sha256((image/'SHA256SUMS').read_bytes()).hexdigest(),helper_sha256=hashlib.sha256((REPO/'scripts/test_graphics.py').read_bytes()).hexdigest())
                result.write_text(json.dumps(row,indent=2)+'\n')
                print(json.dumps({k:row[k] for k in ['arch','label','frame_seconds','memory_mib','latency_us']}),flush=True)
                return row
        finally:
            if qmp: qmp.close()
            if process and process.poll() is None:
                process.terminate()
                try: process.wait(timeout=5)
                except subprocess.TimeoutExpired: process.kill(); process.wait()


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('arch',choices=['arm64','amd64']);p.add_argument('image',type=Path);p.add_argument('output',type=Path);p.add_argument('label');p.add_argument('--logout',default='pointer',choices=['pointer','escape','tab-enter']);a=p.parse_args();run(a.arch,a.image,a.output,a.label,a.logout)
