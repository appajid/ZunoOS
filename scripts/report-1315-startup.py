"""Gate startup evidence by boot, saved text, resources and signed image hashes."""
import json
import difflib
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys

scripts=Path(__file__).resolve().parent
case=runpy.run_path(str(scripts/'check-1315-startup.py'))
logs,disks,retry,require,read,sha,fresh=(case[k] for k in
        ('logs','disks','retry','require','read','sha','fresh'))
observer=runpy.run_path(str(scripts/'observe-1315-startup.py'))
diagnose=runpy.run_path(str(scripts/'diagnose-1315-panic.py'))['diagnose']


def timeline(arch,label,slot,install=False,diagnostic=False):
    out=logs/arch/label
    text=(out/'boot.log').read_text(errors='replace')
    require(re.findall('GRUB_SELECT slot=([AB])',text)==[slot] and
            f'CONFIRM_MARKED slot={slot}' in text and f'HEALTHY slot={slot} version=1.3.15' in text and
            'LOGIN_ACTIVE' in text and 'reboot: Power down' in text, 'Incomplete boot '+label)
    require(not any(x in text for x in ('Kernel panic','] Oops:','Internal error: Oops','HEALTH_FAILED',
            'reboot: Restarting system','startup deadline reached','did not finish starting Settings',
            'ZUNO_APK_VERIFY_FAILED','Out of memory: Killed process')), 'Unexpected failure '+label)
    require(('PRESSURE_CONSOLE_READY' in text)==diagnostic,'Wrong fixture')
    if label not in ('baseline','baseline-cold'):
        q=read(out/'qemu-profile.json')
        accel='hvf' if arch=='arm64' else ('tcg,thread=single' if label in
                         ('signed-1','serial-1','serial-1-cold') else 'tcg')
        require(q['vcpus']==4 and q['memory_mib']==4096 and q['accel']==accel and q['arch']==arch,
                'Wrong QEMU profile')
    require(text.count('ZUNO_APK_START task=install')==int(install),'Install count')
    steps=['ZUNO_APK_START task=install','ZUNO_APK_RUNTIME_READY task=install','ZUNO_APK_INSTALLED',
           'ZUNO_GUIDED INSTALLED'] if install else []
    steps += ['ZUNO_GUIDED APK_ICON','ZUNO_APK_START task=launch','ZUNO_APK_RUNTIME_READY task=launch',
              'ZUNO_ANDROID_TABLET','ZUNO_APK_LAUNCHED']
    offset=0
    for marker in steps:
        offset=text.index(marker,offset)+len(marker)
    def time(marker):
        t,=re.findall(r'^\[\s*([0-9.]+)\].*?'+re.escape(marker),text,re.M)
        return float(t)
    duration=time('ZUNO_APK_LAUNCHED')-time('ZUNO_APK_START task=launch')
    require(duration>0,'Launch interval')
    return round(duration,3)


def completed(arch,label):
    out=logs/arch
    origin=retry['logs']/arch
    base=read(origin/'roots.json')['A']
    note=read(origin/'note-records.json')['cold']['note']
    b=read(out/(label+'.json'))
    folder=disks/arch
    parent=case['bulk']/arch/'assemble/preview.qcow2'
    if label=='reply-1':
        fixture=folder/('observer-base.qcow2' if arch=='amd64' else 'reply-base.qcow2')
        retry['check_parent'](fixture,parent)
        parent=fixture
        require((out/label/'helper.sha256').read_text().strip()==sha(scripts.parent/'config/app-profiles/android-app'),
                'Helper version')
        trace=(out/label/'boot.log').read_text(errors='replace')
        for key in ('ZUNO_QA_INSTALLER_READY','ZUNO_APK_INSTALL_REQUEST','ZUNO_APK_INSTALL_RETURN','ZUNO_APK_INSTALLED'):
            require(trace.count(key)==1,key)
    for phase in (label,label+'-cold'):
        child=folder/(phase+'.qcow2')
        retry['check_parent'](child,parent)
        parent=child
        first=phase==label
        timeline(arch,phase,'B',first,first and label=='reply-1')
        require(fresh['check_boot'](out/phase/'boot.log',arch,first)==b['install' if first else 'cold'],
                'Timing mismatch')
    require(b['note']==note and b['root']['prefix_sha256']==base['prefix_sha256'] and
            b['root']['partition_sha256']==base['partition_sha256'],'Candidate identity')
    retry['retention']['visible'](out/(label+'-cold')/'opened.png',note,(345,120,997,235))
    return dict(ready_s=b['install']['ready_s'],registered_s=b['install']['installed_s'],
                cold_s=b['cold']['open_s'],note=note,image_sha256=base['prefix_sha256'])


def verified(arch,label):
    out=logs/arch/label
    origin=retry['logs']/arch
    note=read(origin/'note-records.json')['cold']['note']
    record=read(out/'verified.json')
    require(record['root']==read(origin/'roots.json')['A'] and record['note']==note and
            record['manifest']==sha(case['work']/arch/'update-manifest.raucm'),'Signed identity')
    retry['check_parent'](disks/arch/(label+'.qcow2'),retry['disks']/arch/'cold.qcow2')
    retry['retention']['visible'](out/'opened.png',note,(345,120,997,235))
    result=dict(note=note,guest_launch_s=timeline(arch,label,'A'))
    if label=='signed-2':
        result.update(read(out/'visible.json'))
    return result


def exercise_observation():
    out=logs/'amd64'
    rows={}
    for label in ('observer','observer-2'):
        timeline('amd64',label,'B',True,True)
        txt=(out/label/'boot.log').read_text(errors='replace')
        matches=re.findall(r'([0-9.]+) sched_wakeup=(\d)',txt)
        require(matches and 'finished' in txt,'Tracepoint observer did not finish')
        screen=(out/label/'first-open.txt').read_text().lower()
        ready=observer['first_screen'](screen)
        require(ready==(label=='observer-2'),'Splash screen handling')
        rows[label]=dict(transitions=matches,welcome_visible=ready)
    return rows


def tests():
    output=[]
    for script in ('test-1315-startup.py','test-android-install-readiness.py'):
        output.extend([script,subprocess.check_output([sys.executable,scripts/script],text=True)])
    # Compare the held-output case against the exact helper used in the signed build.
    # Only the controlled test functions run, not any guest package commands.
    old=case['bulk']/'amd64/assemble/inputs/android-app'
    require(sha(old)=='dcad5ae22ecb534b6562d40415b8ea592d3abd3835220b576a8a8420c3b1a8aa','Old helper identity')
    import tempfile
    import contextlib, io
    stream=io.StringIO()
    with contextlib.redirect_stdout(stream):
        fixture=runpy.run_path(str(scripts/'test-apk-registration.py'))
    output.extend(['test-apk-registration.py',stream.getvalue()])
    src=old.read_text()
    logic=src[src.index('verify_installed()'):src.index('    install -d -m700 "$registry"')]
    prefix=fixture['prefix']
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp)/'functions').write_text(prefix[prefix.index('cmd()'):prefix.index('android()')])
        try:
            subprocess.run(['/bin/sh','-c',prefix+logic+'    echo REGISTERED\nfi\n'],
                cwd=tmp,env={'CASE':'inherited','PATH':'/usr/bin:/bin'},capture_output=True,timeout=1.5)
        except subprocess.TimeoutExpired:
            require((Path(tmp)/'requests').read_text()=='requested\n','Old test case')
            output.append('Prior helper exceeded 1.5 s with a descendant holding stdout for 3 s. '
                          'The candidate returned within the limit and verified registration once.')
        else:
            raise ValueError('The original held descriptor delay was not reproduced')
    return '\n'.join(output)+'\n'


def main():
    os.umask(0o077)
    result=dict(panic=diagnose(),observation=exercise_observation(),architectures={})
    lines=['ZunoOS 1.3.15   |   Kernel panic and Android startup',
           '13 December 2026   |   QEMU 11.1.2   |   4 vCPUs and 4096 MiB per desktop','',
           'Decision   Keep the x86-64 kernel issue open. Reject the serialized profile.',
           'Standard QEMU passed the tested Android workflows on both architectures.',
           'The installer source change still requires a new signed release.','',
           'Standard profiles   |   guest seconds, except the last column',
           'Guest   Fresh ready   Registered    Cold B     Signed A runs     Visible A2*']
    for arch,label,first in [('amd64','baseline','signed-default'),('arm64','native-1','signed-1')]:
        baseline=completed(arch,label)
        signed=[verified(arch,n) for n in (first,'signed-2')]
        fix=completed(arch,'reply-1')
        result['architectures'][arch]=dict(fresh=baseline,signed_A=signed,installer_candidate=fix)
        lines.append(f"{arch:6} {baseline['ready_s']:11.2f} {baseline['registered_s']:12.2f}  "
                     f"{baseline['cold_s']:8.2f}   {signed[0]['guest_launch_s']:7.2f} / "
                     f"{signed[1]['guest_launch_s']:6.2f}    {signed[1]['host_launch_to_reading_pane_s']:8.2f}")
    serial=verified('amd64','signed-1')
    serial_dir=logs/'amd64/serial-1'
    failed=(serial_dir/'boot.log').read_text(errors='replace')
    require('ZUNO_APK_RUNTIME_READY task=install' in failed and 'ZUNO_APK_INSTALLED' not in failed
            and 'ZUNO_GUIDED INSTALLED' not in failed and 'terminating on signal' in failed
            and 'Kernel panic' not in failed and 'Installation did not finish' in (serial_dir/'checkpoint.txt').read_text()
            and read(serial_dir/'qemu-profile.json')['accel']=='tcg,thread=single','Serial failure evidence')
    result['serialized']=dict(fresh_install='FAIL',signed_A=serial)
    lines += ['','Ready and registered are measured from the start of the installer. Cold',
              'times measure launch request to the Android task marker. *Visible A2 is',
              'host wall time from the icon click through selecting and reading the saved',
              'note on the second standard signed boot. It includes UI test overhead.',
              'VM runs overlapped. The times are observations under variable host load.',
              'No timeout was extended. ARM64 used HVF and x86-64 used default TCG.','',
              'Each clean-profile install on B used the same 1.3.15 candidate as the',
              'pre-signing trials. The signed A runs used separate children of the',
              'verified 1.3.15 updater retry. All reported app data passes required a',
              'tablet window, exact note text in the reading pane and clean poweroff.',
              'Each final slot readback matched the corresponding signed root hash.',
              'No signing or in-place change to a release image was performed.','',
              'Installer fix   |   isolated QA service override on B']
    for arch,record in result['architectures'].items():
        fix=record['installer_candidate']
        lines.extend([f"{arch}   registered {fix['registered_s']:.2f} s   cold launch {fix['cold_s']:.2f} s   "
                      f"saved text “{fix['note']}”", '  Root SHA-256   '+fix['image_sha256']])
    lines.extend(['','An inherited stdout descriptor can hold the original command substitution',
        'open after the client returns. A controlled test held stdout for three',
        'seconds. The old code missed the 1.5 s test limit. The revised helper',
        'passed using a private runtime file and reading up to 4096 bytes of reply.',
        'It logs request and return, then independently validates the installed',
        'APK digest and launcher activity. There was one request per guest.',
        'The change ran from /run for installation only. After cold boot the',
        'ordinary 1.3.15 launcher read the note. This isolates the installer change.',
        'The experiment does not establish the cause of the serialized timeout.','',
        'Original x86-64 failure   |   unresolved',
        'At 117.959 guest seconds the original fresh-1 run reported an int3 in',
        'ttwu_do_activate during interrupt processing for a completed read. At',
        '118.003 seconds the kernel panicked before Android installer readiness.',
        'The staged M12 kernel and build copy matched. 41 bytes before and 21 after',
        'the two-byte site matched a unique kernel location. Its jump table entry',
        'resolves to sched_wakeup. The kernel has 66 90 and the log shows eb 50.',
        'The log is consistent with a runtime code change. It cannot establish why',
        'the exception was delivered or which component caused it. See panic.json.',
        'Neither standard diagnostic guest observed a change from zero while',
        'sampling the tracefs sched_wakeup enable flag. Short events can be missed.',
        'The first diagnostic screenshot showed the splash screen. It was rejected',
        'as UI proof. The corrected repeat required the Notepad welcome screen.',
        'The checker now rejects kernel oops and panic messages anywhere in the',
        'boot log even after the event cursor advances. See local-checks.txt.','',
        'Rejected experiment   |   x86-64 TCG with thread=single',
        f"Signed A opened the original note in {serial['guest_launch_s']:.2f} s. The separate fresh",
        'installer reached runtime readiness in 471.90 s but never registered',
        'Notepad. The 1100 s UI wait expired. Its checkpoint showed a retry',
        'message. That guest was stopped and its disk is a failed test artifact.',
        'No recurrence of the original panic was observed in these tests.',
        'This is insufficient to close the intermittent panic or certify Beta.',
        'Physical ARM64 remains pending. Android vendor media warnings were',
        'outside the note test. No audio or camera result is claimed.','',
        'Artifacts   |   logs, screenshots, local checks and SHA-256 list on HD2',
        'Large disks   '+str(disks),
        'Original panic log   ../amd64/fresh-1/boot.log',
        'Prior signed image evidence   ../recovered-picker-retry/Evidence-SHA256SUMS',
        'Reference for Linux x86 runtime instruction changes',
        'https://github.com/torvalds/linux/blob/master/arch/x86/kernel/alternative.c',
        'Reference for QEMU thread modes',
        'https://www.qemu.org/docs/master/devel/multi-thread-tcg.html'])
    local=tests()
    source=Path('config/app-profiles/android-app')
    candidate=scripts.parent/source
    old=case['bulk']/'amd64/assemble/inputs/android-app'
    require(sha(old)==sha(case['bulk']/'arm64/assemble/inputs/android-app'),'Original helpers differ')
    patch=''.join(difflib.unified_diff(old.read_text().splitlines(True),candidate.read_text().splitlines(True),
                                        fromfile='a/'+str(source),tofile='b/'+str(source)))
    require('ZUNO_APK_INSTALL_RETURN' in patch,'Missing installer patch')
    result['source']={'original_sha256':sha(old),'candidate_sha256':sha(candidate)}
    (logs/'android-app.patch').write_text(patch)
    for log in logs.rglob('*.log'):
        text=log.read_text(errors='replace')
        require(not any(tag in text for tag in ('Kernel panic','] Oops:','Internal error: Oops')),str(log))
    for name,obj in [('panic',result['panic']),('measurements',result)]:
        (logs/(name+'.json')).write_text(json.dumps(obj,indent=2)+'\n')
    (logs/'local-checks.txt').write_text(local)
    (logs/'Verified-results.txt').write_text('\n'.join(lines)+'\n')
    sums=logs/'Evidence-SHA256SUMS'
    files=sorted(f for f in logs.rglob('*') if f.is_file() and not f.is_symlink()
                 and f!=sums and f.name!='.DS_Store')
    sums.write_text(''.join(f'{sha(f)}  {f.relative_to(logs)}\n' for f in files))
    subprocess.run(['shasum','-a','256','--quiet','-c',sums.name],cwd=logs,check=True)
    print(len(files),'files verified',sha(sums))


if __name__=='__main__':
    main()
