"""Independently validate signed B, GUI evidence, saved data and panic diagnostics."""
import hashlib,json,os,re,runpy,subprocess,sys
from pathlib import Path
scripts=Path(__file__).resolve().parent
ui=runpy.run_path(str(scripts/'verify-1316-note-list.py'))
st=ui['st']
logs,disks,read,sha,require,retry,signed=(st[k] for k in ('logs','disks','read','sha','require','retry','signed'))
panic=runpy.run_path(str(scripts/'analyze-1316-panic.py'))
checker=runpy.run_path(str(scripts/'report-1316-automatic-rollback.py'))

def check_arch(arch):
    out,folder=logs/arch,disks/arch
    proof=signed['check_proof'](arch)
    checker['verify_cms'](arch)
    previous=retry['logs']/arch
    root=read(previous/'roots.json')['B']
    note_data=read(previous/'note-records.json')['cold']
    note=note_data['note']
    records=read(out/'note-records.json')
    require(set(records)=={'seed','cold1','cold2','cold3'} and all(r==note_data for r in records.values()),'SQLite continuity')
    text=(out/'notepad-audit.log').read_text(errors='replace')
    require(text.count('POINT_OPEN')==4 and 'reboot: Power down' in text,'Audit completion')
    result={'signed_root':root,'proof':proof,'note':note,
        'note_sha256':hashlib.sha256(json.dumps(note_data['records'],separators=(',',':')).encode()).hexdigest(),
        'independent':[],'fresh':[]}
    for label in ('cold1','cold2','cold3'):
        retry['check_parent'](folder/(label+'.qcow2'),retry['disks']/arch/'cold.qcow2')
        times=st['inspect'](arch,label)
        ui['check_opened'](out/label,note)
        require(times==read(out/label/'result.json') and root==read(out/label/'root.json'),'Cold result')
        times.update(read(out/label/'reading.json'))
        result['independent'].append(times)
    require(read(st['work']/'tester-media'/arch/'result.json')['proof']==proof,'Fresh proof')
    retry['check_parent'](folder/'inputs.qcow2',st['bulk']/'tester-tests'/arch/'first-B.qcow2')
    for label in ('fresh1','fresh2'):
        entry=read(out/(label+'.json'))
        cold=entry['cold_label']
        require(entry['root']==root and entry['note']==note and entry['slot']=='B' and
                entry['version']=='1.3.16' and entry['arch']==arch,'Signed install')
        retry['check_parent'](folder/(label+'.qcow2'),folder/'inputs.qcow2')
        retry['check_parent'](folder/(cold+'.qcow2'),folder/(label+'.qcow2'))
        require(st['inspect'](arch,label,True)==entry['install'] and st['inspect'](arch,cold)==entry['cold'],'Fresh trace')
        ui['check_opened'](out/cold,note)
        initial=out/label/'saved-reading-view.png'
        listed,detail=(ui['has'](initial,note,ui[k]) for k in ('row','pane'))
        require(listed or detail,'No text after save')
        result['fresh'].append(dict(install=entry['install'],cold=entry['cold'],label=cold,
                                     after_save_list=listed,after_save_detail=detail))
    return result

def observation():
    out=logs/'amd64'/'observe1'
    log=out/'boot.log'
    text=log.read_text(errors='replace')
    require('welcome to notepad' in (out/'first-open.txt').read_text().lower(),'Welcome screen')
    times=st['check']['fresh']['check_boot'](log,'amd64',True,'1.3.16')
    require(text.count('ZUNO_APK_INSTALL_REQUEST')==text.count('ZUNO_APK_INSTALL_RETURN rc=0')==1 and
            'Oops:' not in text and 'Kernel panic' not in text,'Observation')
    rows=[(float(t),s.strip()) for t,s in re.findall(r'TRACE_SAMPLE ([0-9.]+) ((?:[\w.-]+:[01]:[01] *)+)',text)]
    require(len(rows)==int(re.search(r'TRACE_FINISHED (\d+)',text)[1]),'Sample count')
    start=panic['unique_t'](text,'ZUNO_APK_START task=install')
    ready=panic['unique_t'](text,'ZUNO_APK_RUNTIME_READY task=install')
    require(rows[0][0]<start<ready<rows[-1][0],'Coverage')
    states=[]
    for t,v in rows:
        if not states or states[-1][1]!=v:
            states.append((t,v))
    return dict(times=times,samples=len(rows),first_s=rows[0][0],last_s=rows[-1][0],install_s=start,
                ready_s=ready,max_gap_s=round(max(b[0]-a[0] for a,b in zip(rows,rows[1:])),3),
                flags='instance:sched_wakeup:sched_switch',transitions=states)

def tests():
    outputs=[]
    for script in ('test-1315-startup.py','test-android-install-readiness.py','test-apk-registration.py'):
        outputs.append(script+'\n'+subprocess.check_output([sys.executable,scripts/script],text=True))
    return '\n'.join(outputs)

def check_sidebar():
    base=logs/'arm64'
    previous=base/'list-check'
    trial=base/'list-check-2'
    original=(previous/'save-confirmation.txt').read_text()
    tutorial=ui['qa']['saved_help']
    require(tutorial(original) and all(tutorial(s) for s in ('double-tap','doubletap','Double Tap'))
            and not tutorial('maple river east'),'Tutorial recognition')
    details=read(trial/'panes.json')
    note=read(retry['logs']/'arm64'/'note-records.json')['cold']['note']
    require(details==dict(initial_list=False,initial_detail=True,initial_empty_message=True,
        back_used=True,list_checked=True,selected_text=note),'Unexpected sidebar status')
    retry['check_parent'](disks/'arm64/list-check-2.qcow2',disks/'arm64/inputs.qcow2')
    for name,box in [('after-save','pane'),('list','row'),('selected','pane')]:
        require(ui['has'](trial/(name+'.png'),note,ui[box]),name)
    for name in ['fresh1','fresh2','list-check-2']:
        capture=base/name/('after-save.txt' if name=='list-check-2' else 'saved-reading-view.txt')
        require('no notes found' in capture.read_text().lower(),'Missing sidebar observation')
    details['times']=st['inspect']('arm64','list-check-2',True)
    return details

def review_logs():
    fault=re.compile(r'Kernel panic|Oops:|\] BUG:|WARNING: CPU|HEALTH_FAILED|startup deadline reached|'
        r'did not finish starting Settings|watchdog:.*lockup|out of memory|oom-kill|reboot: Restarting system|'
        r'general protection fault|Unable to handle kernel|rcu:.*stall|blocked for more than|'
        r'ZUNO_APK_(INSTALL_UNCONFIRMED|VERIFY_FAILED)',re.I)
    results={}
    for path in sorted(logs.rglob('boot.log')):
        text=path.read_text(errors='replace')
        name=str(path.parent.relative_to(logs))
        require(not fault.search(text),name+' system failure')
        require('ZUNO_M9 HEALTHY slot=B version=1.3.16' in text and 'ZUNO_APK_LAUNCHED' in text,name)
        interrupted=name=='arm64/list-check'
        require(('reboot: Power down' in text)==(not interrupted),name+' shutdown')
        if interrupted:
            require('terminating on signal 15' in text,'Original harness exit')
        results[name]={'power_down':not interrupted,'input_lag_warnings':text.count('client bug:')}
    require(len(results)==17,'Unexpected guest log count')
    return results

def describe(arch,data):
    def fmt(values):
        return ', '.join(f'{n:.3f}' for n in values)
    cold=data['independent']
    fresh=data['fresh']
    return f"""{'x86-64 / TCG' if arch=='amd64' else 'ARM64 / HVF'}
  Original note     {data['note']}
  Cold launches     {fmt(r['open_s'] for r in cold)} s
  Visible reading   {fmt(r['visible_seconds'] for r in cold)} s
  Fresh installs    {fmt(r['install']['installed_s'] for r in fresh)} s
  First launch      {fmt(r['install']['open_s'] for r in fresh)} s
  Post-boot launch  {fmt(r['cold']['open_s'] for r in fresh)} s
  Slot B SHA-256    {data['signed_root']['partition_sha256']}
  Note rows SHA-256 {data['note_sha256']}"""

def main():
    os.umask(0o077)
    st['evidence'](retry['logs'],st['pin'])
    st['evidence'](st['work']/'tester-media',st['media_pin'])
    p=panic['analyze']()
    obs=observation()
    summary={arch:check_arch(arch) for arch in ('amd64','arm64')}
    sidebar=check_sidebar()
    scans=review_logs()
    require(all(not t['after_save_list'] and t['after_save_detail'] for t in summary['arm64']['fresh']),
            'Unexpected ARM tablet panes')
    local=tests()
    files=['stability-1316.py','fresh-stability-1316.py','audit-stability-1316.py',
           'analyze-1316-panic.py','observe-1316-startup.py','verify-1316-note-list.py',
           'report-stability-1316.py','fresh-apps-ui.py','check-1314-fresh-apps.py','test-fresh-uninstall.py']
    result=dict(date='2026-12-13',version='1.3.16',slot='B',architectures=summary,
        historical_panic=p,diagnostic=obs,arm64_sidebar=sidebar,review=scans,
        historical_panic_resolved=False,physical_arm64='pending',
        inputs=dict(retry_evidence=st['pin'],media_evidence=st['media_pin']),
        script_hashes_at_review={s:sha(scripts/s) for s in files})
    report=f"""ZunoOS Managed Alpha 1.3.16   |   Android startup   |   13 December 2026

PASS for the repeated desktop test. The earlier x86-64 panic remains open.
Physical ARM64 testing is pending. This run does not clear Beta readiness.

Scope and evidence
Signed slot B in QEMU 11.1.2 with four vCPUs and 4 GiB per guest. Public
signature checks and both previous evidence manifests passed. The installed
tests used separate children of the same recovered picker-retry disk. Each
fresh pair started with a separate copy-on-write child of the clean tester
installation with only the Notepad APK added as input. No signed image changed.

14 ordinary desktop boots completed. Per architecture, three independent
cold launches reopened the original saved note. Two guided installs each
registered once, opened from the launcher and saved text. Both new notes
reopened after a separate cold boot. Every reopen showed the expected text
in both the tablet list and selected reading pane. All 14 confirmed B and
powered down cleanly. No observed kernel panic or Android startup deadline.

{describe('amd64',summary['amd64'])}

{describe('arm64',summary['arm64'])}

Cold and first launch times run from guest launch request to APK_LAUNCHED.
First launches reuse Android from the install. Fresh install times end at
APK registration. Visible reading is measured on the host through the UI
check, including automation. The two clocks differ. Guests sometimes ran
concurrently and logs include input lag. These are stability observations,
not controlled performance benchmarks.

The complete B partition and signed prefix matched for each independent
cold trial and each fresh pair. Read-only rescue checked SQLite integrity
and identical records, including metadata, on the original and all three
independent children for each guest. The note hash covers compact JSON
of the records. The fresh pairs use visual checks for persistence.

Earlier x86-64 failure
The original crash was in the 1.3.15 pre-signing trial. The pinned kernel
and original trace hashes are in Results.json. At {p['first_fault_s']:.6f} s,
{p['install_to_fault_s']:.6f} s after install started and before Android was ready, CPU 1
reported int3 at {p['function']} during a page-read completion
and wakeup. The local kernel maps the site to {p['tracepoint']}. The second
Oops header arrived {p['header_gap_ms']:.3f} ms later. The interleaved CPU 2 label and
duplicate register dump cannot independently identify its fault location.
The fatal interrupt exception stopped the guest at {p['panic_s']:.6f} s.

The bytes at the tracepoint differ between the stored image and the log.
Linux can use a temporary INT3 during runtime instruction changes. That is
one possible explanation, not a demonstrated cause. Upstream context
https://github.com/torvalds/linux/blob/master/arch/x86/kernel/alternative.c
https://github.com/torvalds/linux/blob/master/arch/x86/kernel/jump_label.c

One separate instrumented x86-64 install reached the welcome screen.
{obs['samples']} samples from {obs['first_s']:.2f} to {obs['last_s']:.2f} guest seconds covered Android
startup. No sampled trace instance showed sched_wakeup or sched_switch
enabled. The maximum sampling gap was {obs['max_gap_s']:.2f} s. Brief changes and other
consumers remain possible. No kernel fix or emulator attribution is proven.
Keep the original trace and capture a full untruncated serial log if it recurs.

Exceptions and fixes
One ARM64 firmware copy failed before QEMU launch with host error 28.
Temporary firmware now uses the overlay drive. The saved second test
resumed on a new child, fresh2-cold-2. No guest boot counted for the
empty fresh2-cold directory.
After both ARM64 fresh saves, the tablet detail showed the note while
the sidebar still said "No notes found". The first supplemental test
stopped at the tutorial because OCR omitted the hyphen in "double-tap".
It is excluded from passes. The harness now accepts the captured wording.
In a separate successful retest, Back refreshed the list and selecting
the row reopened the note. This is a workaround. The APK is unchanged.
The report checks list and reading crops separately to avoid false passes.

17 desktop logs reviewed, including the instrumented run, the interrupted
tutorial test and its retest. Supplemental runs are excluded from the 14.
No physical tests, signing changes or publication were performed.
Large disks remain on Seagate under ZunoOS-android-installer-1316-r1/startup-stability-r1.
"""
    (logs/'local-checks.txt').write_text(local)
    (logs/'Results.json').write_text(json.dumps(result,indent=2)+'\n')
    (logs/'Verified-results.txt').write_text(report)
    sums=logs/'Evidence-SHA256SUMS'
    paths=sorted(f for f in logs.rglob('*') if f.is_file() and not f.is_symlink() and f!=sums and f.name!='.DS_Store')
    sums.write_text(''.join(f'{sha(f)}  {f.relative_to(logs)}\n' for f in paths))
    subprocess.run(['shasum','-a','256','--quiet','-c',sums.name],cwd=logs,check=True)
    print(len(paths),'verified',sha(sums))

if __name__=='__main__':
    main()
