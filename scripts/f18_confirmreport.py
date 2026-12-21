"""Fail closed on missing controls, guest errors, test overlap or wrong root identity."""
from f18_trial import *
from statistics import median
from collections import defaultdict
import datetime
inv,assets=inputs()
patch=scripts.parent/'config/updates/zuno-update-health.service.d/20-rauc-ready.conf'
patchid=sha(patch)
results={}
timings=[]
eligible=[]
tables=[]
replays=[]
def record(p):
    s=read(p/'serial.json')
    need(s['status']==0 and s['samples']>0 and s['task']==p.name and not s['collisions'],p.name)
    if p not in eligible:eligible.append(p)
def sane(log):
    text=log.read_text(errors='replace')
    need(not re.search(r'Kernel panic|Oops:|oom-kill:|Out of memory:|EXT4-fs error|File system check failed|fsck exited|SQUASHFS error|I/O error',text),'unexpected error '+str(log))
    need('LOGIN_ACTIVE' in text and 'reboot: Power down' in text,'desktop and shutdown')
    return text
probe=completed('probe','both')
record(probe)
for cpu in arches:
    f=completed('fixture',cpu)
    record(f)
    fixtures=read(f/'fixtures.json')
    need(fixtures['index']==ipin and fixtures['dropin']==patchid and stamp(Path(fixtures['parent']))==fixtures['stamp'],'patch and parent')
    need(read(probe/'verified.json')['roots'][cpu]==inv[cpu]['root_sha256'],'expected root')
    groups=defaultdict(list)
    for n in [1,2,6 if cpu=='arm64' else 3]:
        p=evidence/f'series-{cpu}-{n}'
        record(p)
        for r in read(p/'results.json'):
            mode=r['mode']
            name=r['case']
            log=p/cpu/name/'boot.log'
            t=sane(log)
            need(sha(log)==r['log_sha256'] and r['arch']==cpu and r['retries']==t.count('CONFIRM_RETRY'),'boot log')
            load=r['load']
            need(len(load)==3 and min(c/s for s,c in load)>.65 and max(s for s,c in load)<310,'workers')
            need(r['delay']==fixtures['modes'][mode]['delay'],'controlled delay')
            need(t.count('CONFIRM_MARKED slot=')==1 and 'CONFIRM_MARKED slot='+r['slot'] in t,'confirmation count')
            if mode in ('fault','hung'):
                need(re.findall(r'GRUB_SELECT slot=([AB])',t)==['B','A'] and 'HEALTHY slot=B' not in t and 'HEALTHY slot=A version=1.3.10' in t and t.count('reboot: Restarting system')==1,'fallback')
                need(r['slot']=='A' and 'CONFIRM_MARKED slot=B' not in t,'unexpected B mark')
                if mode=='hung':
                    need('Z19_OWNED' not in t and 19.5<=r['stop']-r['activation']<=27 and
                         r['stop']<r['reboot']<r['activation']+30,'stall limit')
                else:need('HEALTH_FAILED slot=B version=1.3.16' in t,'masked desktop')
            else:
                need(r['slot']=='B' and 'HEALTHY slot=B version=1.3.16' in t and 'HEALTH_FAILED' not in t and
                     'persistent_data=1 root_ro=1 builtin_verified=true' in t,'B health')
                need(r['stop']>r['mark']>r['frame'],'health ordering')
                if mode in ('ready','fixed'):
                    need(r['retries']==0 and r['owned']<=r['mark'],'first-call confirmation')
                if mode=='slow':
                    timeouts=re.findall(r'\[\s*([0-9.]+)\] [^\n]*?CONFIRM_RETRY .*?exit status: 124',t)
                    need(timeouts and r['activation']<float(timeouts[0])<r['owned'],'timeout during service activation')
            r['log']=str(log.relative_to(evidence))
            groups[mode].append(r)
    need({k:len(v) for k,v in groups.items()}==dict(stock=2,ready=2,slow=3,fixed=3,fault=1,hung=1),'coverage')
    for m in ('stock','ready','slow','fixed'):
        x=groups[m]
        deltas=[r['frame_to_mark'] for r in x]
        timings.append(dict(arch=cpu,mode=m,runs=len(x),retries=sum(r['retries'] for r in x),median_frame_to_mark=median(deltas),
            median_health=median(r['healthy'] for r in x),range_frame_to_mark=[min(deltas),max(deltas)]))
    qa=completed('qualify',cpu)
    record(qa)
    v=read(qa/'verified.json')
    need(len(v['boots'])==2 and v['signed'] is False and v['patch']==patchid and v['parent_index']==ipin,'installed drop-in')
    for boot in v['boots']:
        p=qa/cpu/boot['case']/'boot.log'
        t=sane(p)
        need(sha(p)==boot['log'] and 'CONFIRM_RETRY' not in t and 'HEALTH_FAILED' not in t and 'CONFIRM_MARKED slot=B' in t and 'Z19_' not in t,'clean preview')
    lab=completed('late',cpu)
    record(lab)
    spec=read(lab/'fixtures.json')
    delay=read(lab/'delay.json')
    need(delay['parent']==fixtures['parent'] and delay['stamp']==fixtures['stamp'] and
         spec['index']==ipin and spec['dropin']==patchid and stamp(Path(spec['parent']))==spec['stamp'],'late fixture')
    batch=evidence/f'series-{cpu}-7'
    record(batch)
    pair=read(batch/'results.json')
    need(len(pair)==2 and {r['mode'] for r in pair}=={'late','protected'},'paired recovery')
    for r in pair:
        log=batch/cpu/r['case']/'boot.log'
        t=sane(log)
        need(sha(log)==r['log_sha256'] and r['arch']==cpu and r['retries']==t.count('CONFIRM_RETRY'),'replay')
        need(len(r['load'])==3 and all(e<310 and c/e>.65 for e,c in r['load']),'load')
        need(r['delay']==spec['modes'][r['mode']]['delay']==17 and r['frame']-r['session']>=31.9 and
             t.count('CONFIRM_MARKED slot=')==1 and t.count('Z19_SESSION_WAIT')==1,'controlled replay')
        order=re.findall(r'GRUB_SELECT slot=([AB])',t)
        if r['mode']=='late':
            need(order==['B','A'] and 'HEALTHY slot=A version=1.3.10' in t and 'HEALTHY slot=B' not in t and
                 'CONFIRM_MARKED slot=A' in t and 'HEALTH_FAILED slot=B version=1.3.16' in t and
                 t.count('exit status: 124')==r['retries']==2,'reproduced fallback')
        else:
            need(order==['B'] and 'HEALTHY slot=B version=1.3.16' in t and 'HEALTH_FAILED' not in t and
                 'CONFIRM_MARKED slot=B' in t and not r['retries'] and r['owned']<r['frame']<r['mark'],'prevented fallback')
        r['log']=str(log.relative_to(evidence))
        label='x86-64' if cpu=='amd64' else 'ARM64'
        fixed=r['mode']=='protected'
        check='Readiness check' if fixed else 'Original'
        event='B confirmed' if fixed else 'B refused, A recovered'
        end=r['mark'] if fixed else r['failed']
        replays.append(f"| {label} | {check} | {r['activation']:.2f} | {r['frame']:.2f} | {r['retries']} | {event} | {end:.2f} |")
    results[cpu]=dict(instrumented=groups,installed=v,late_desktop=pair,late_root=delay)
ledger=sorted([read(d/'serial.json') for d in eligible],key=lambda s:s['start'])
need(all(a['end']<=b['start'] for a,b in zip(ledger,ledger[1:])),'concurrent accepted jobs')
alljobs=[read(s) for stage in ('probe','fixture','late','series','qualify') for s in evidence.glob(stage+'-*-*/serial.json')]
excluded=[s for s in alljobs if s not in ledger]
write(out/'measurements.json',dict(index=ipin,cms=cpin,dropin_sha256=patchid,summary=timings,guests=results))
write(out/'isolation.json',dict(accepted=ledger,excluded=excluded))
for t in timings:
    label='x86-64' if t['arch']=='amd64' else 'ARM64'
    lo,hi=t['range_frame_to_mark']
    change='Readiness check' if t['mode'] in ('ready','fixed') else 'Original'
    delay='12 s' if t['mode'] in ('slow','fixed') else 'None'
    tables.append(f"| {label} | {delay} | {change} | {t['runs']} | {t['retries']} | {t['median_frame_to_mark']:.3f} ({lo:.3f}–{hi:.3f}) | {t['median_health']:.3f} |")
replay_table='\n'.join(replays)
table='\n'.join(tables)
need(sum(t['retries'] for t in timings if t['mode']=='slow')==6 and not any(t['retries'] for t in timings if t['mode']!='slow'),'unexpected observations')
qa_table='\n'.join('| '+label+' | '+str(x['original_size'])+' | '+str(x['size'])+' | '+format(x['size']-x['original_size'],'+,d')+' |' for cpu,label in [('amd64','x86-64'),('arm64','ARM64')] for x in [results[cpu]['installed']])
samples=sum(r['samples'] for r in ledger)
stalls=[results[c]['instrumented']['hung'][0] for c in ('amd64','arm64')]
stall_times=[round(r['reboot']-r['activation'],2) for r in stalls]
clock=datetime.datetime.now().astimezone().isoformat(timespec='seconds')
report=f"""# ZunoOS 1.3.16 revision 2 · Slot confirmation

{clock} · Private QEMU engineering results

**The readiness fix passed the controlled tests on x86-64 and ARM64.** Six original boots with a 12-second RAUC delay hit the eight-second timeout. All six matched patched boots marked B on the first call. A further late-desktop comparison reproduced two timeouts and fallback on both CPUs. The protected runs stayed on B. CPU pressure alone caused no retry in either arm of the comparison. The signed revision 2 package is unchanged. The fix still needs integration and qualification in a newly signed release.

## Diagnosis and change

The [earlier x86-64 log](../../f17-isolated-r1/original/amd64/androidkeep-1/boot.log) shows the first login frame at 77.94 s, two failed busctl calls at 86.31 and 94.67 s and a B health failure at 94.92 s. A recovered. That run overlapped other work and did not measure RAUC ownership. Its exact initiating cause remains unknown.

Both signed B roots use a D-Bus activated RAUC service and the same health unit. The updater gives a busctl process eight seconds. Previously the call to mark the slot good could spend that budget waiting for cold service activation. The updater repeats its prerequisite checks after an error, until the 45-second loop window is exhausted. In the delayed controls the timeout occurred after service startup began and before the service logged its post-registration marker. Those boots recovered on the second call and did not exhaust the entire health window.

The [systemd drop-in](source/20-rauc-ready.conf) starts RAUC synchronously after the existing mount dependencies. Since RAUC uses Type=dbus, systemctl waits for the service to acquire its D-Bus name. A timeout bounds the command to 20 seconds plus a one-second termination grace. Failure triggers the existing unit failure policy. On success the original updater still validates the desktop frame, built-ins, platform response, persistent state, root identity and returned slot. The 45-second health loop starts after readiness. The 90-second systemd start limit and eight-second RPC timeout are unchanged. RAUC stops after idle confirmation. No permanent worker or new runtime dependency was added.

## Matched QEMU boots

| CPU | Added activation delay | Setup | Boots | Mark retries | Frame to mark, median (range), s | Median health timestamp, s |
|---|---|---|---:|---:|---:|---:|
{table}

Each boot used a fresh Seagate overlay from the same staged B checkpoint per architecture. QEMU used four vCPUs and 4 GiB, TCG for x86-64 and HVF for ARM64. Three host CPU workers ran throughout each instrumented boot. Each worker's measured CPU time exceeded 65% of its elapsed time. The timing controls and readiness change were passed to systemd on B only. A 12-second pre-start sleep modeled delayed activation separately from CPU load. The comparison used both test orders. The telemetry records guest monotonic timestamps from service pre-start, post-registration, first frame, updater confirmation, idle stop and health. Post-registration logging can lag actual bus acquisition. These small samples do not establish a general boot speedup.

## Reproducing the unintended rollback

In a separate paired experiment, an unsigned test copy delayed the desktop shell by 32 seconds after Weston launched it. The normal Wayland socket could still start. Both arms of each pair used this same B image, three CPU workers and a 17-second RAUC pre-start delay. Only the protected arm included the readiness change. Times below are guest seconds since the B kernel boot. The last column records the health failure or confirmation on B.

| CPU | Policy | RAUC start | First frame | Timeouts | Outcome | B decision |
|---|---|---:|---:|---:|---|---:|
{replay_table}

The original policy started RAUC only after the frame, leaving insufficient time for two failed calls and another retry. Both controls fell back to A. The protected boots started RAUC while the shell was delayed, confirmed only after the frame, then reached the B desktop. This reproduces the failure sequence with specific injected delays. It cannot establish why the historical host stalled or guarantee success at every service latency.

## Safety and installed previews

On each CPU the session-masked case and the 30-second RAUC delay case left B unconfirmed, restarted and reached healthy 1.3.10 A with graphical login. A was selected without operator intervention. With activation delayed for 30 seconds, the guest restarted after {stall_times[0]} s on x86-64 and {stall_times[1]} s on ARM64 from the activation marker. Neither reached the service readiness marker. Both cases used disposable test settings.

| CPU | Original B payload bytes | Engineering payload bytes | Compressed delta |
|---|---:|---:|---:|
{qa_table}

The [offline installer](source/install-confirmation.sh) added the same {patch.stat().st_size}-byte drop-in to private copies of the verified B roots. The build compared the merged and compressed trees, modes and owners, checked readback and verified unchanged A. These unsigned engineering images retained the 1.3.16 version label for comparison. Each passed a first B boot and a subsequent cold boot, with visible System identity, login and clean power-off. They ran without artificial delays, host workers or test credentials on the kernel command line. Compressed size reflects repacking.

## Applying the change to a new candidate

Run `sh config/updates/install-confirmation.sh "$staging_root"` against a fresh offline Linux staging root before building the next system payload. The helper checks the identity of the original health unit and the RAUC D-Bus contract, and refuses an existing override. Preserve the directory layout with `20-rauc-ready.conf` under `config/updates/zuno-update-health.service.d/`. Only the readiness override belongs in the payload. Keep all guest delays, service masks and credentials out of the release. The current signed images and historical build recipes have not been updated.

## Limits and next validation

No physical ARM64 test, publication, deployment or use of private signing keys. Keep Beta on hold. Recheck a signed successor across the clean update, rollback and recovery paths and repeat naturally contended boots and extended soak. Slow activation was reproduced. The earlier x86-64 kernel panic remains a separate unresolved issue.

[Measurements and input hashes](measurements.json) · [Queue ledger](isolation.json) · [Evidence checksums](SHA256SUMS)

The 32 accepted test cases comprise 20 matched boots, 4 forced-failure cases, 4 late-desktop comparisons and 4 installed preview boots. Each case with a recovery reboot counts once. The accepted jobs used the shared lock, including image assembly, scanning and hashing. Across {samples} approximately one-second samples the monitor found no conflicting jobs. Short external activity can escape polling. No other VM was used to generate load.
"""
if excluded:
    need({s['task'] for s in excluded}=={'series-arm64-3'} and all(not s['collisions'] for s in excluded),'review excluded jobs')
    report+='\n## Other attempts\n\n'+(scripts/'f19-attempts.md').read_text()
sources=out/'source'
sources.mkdir()
for p in [scripts/'f19-attempts.md',patch,patch.parent.parent/'install-confirmation.sh',scripts/'f19-preview.sh',scripts/'fresh-apps-ui.py',scripts/'run-managed-alpha-qemu.py']+[scripts/('f18_'+name+'.py') for name in ['fixture','late','series','confirmreport','qualify','probe','common','trial','vm','queue']]:
    shutil.copyfile(p,sources/p.name)
write(out/'Verified-results.md',report)
secrets=[x.encode() for row in read(scripts.parent/'config/c2-credentials.local.json').values() for x in row.values()]
files=sorted(p for d in eligible+[out] for p in d.rglob('*') if p.is_file() and p!=out/'console.log')
for path in files:
    if path.suffix in ('.log','.json','.txt'):
        data=path.read_bytes()
        need(not any(s in data for s in secrets),'private data in '+str(path))
write(out/'SHA256SUMS',''.join(sha(p)+'  '+os.path.relpath(p,out)+'\n' for p in files))
for line in (out/'SHA256SUMS').read_text().splitlines():
    h,name=line.split('  ',1)
    need(sha(out/name)==h,name)
print(len(files),'checksums verified')
