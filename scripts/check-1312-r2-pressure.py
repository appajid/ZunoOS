"""Sustain guest memory reclaim while timing native Files and checking cold persistence."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import tempfile
import time

from test_desktop import chord

scripts = Path(__file__).resolve().parent
control = runpy.run_path(str(scripts / 'test-fresh-retention-ab.py'))
memory = runpy.run_path(str(scripts / 'check-1312-r2-memory.py'))
session = memory['session']
release, require = session['release'], session['require']
bulk = release['package'].parent / 'ZunoOS-1312-r2-pressure'
reports = release['evidence'] / 'sustained-memory-pressure'
check = control['support']['check']

# Keep real tmpfs pages resident. Repeated buffered reads of a larger, read-only
# block range then compete for cache. A second process samples independently of I/O.
worker = r'''set -eu
cd /run/pressure-test
free=$(awk '/^MemAvailable:/ {print int($2/1024)}' /proc/meminfo)
n=$((free-145))
test "$n" -ge 450 && test "$n" -le 820
mount -t tmpfs -o size=820M tmpfs pages
dd if=/dev/zero of=pages/held bs=1M count="$n" status=none
echo "$n" > held
sample() {
    awk '/^MemAvailable:/ {a=$2} /^pgscan_(kswapd|direct) / {s+=$2} /^oom_kill / {o=$2}
        FILENAME=="/proc/uptime" {printf "SAMPLE %.2f %d %d %d\n",$1,a,s,o}' /proc/meminfo /proc/vmstat /proc/uptime
}
sample > samples
touch ready
(while ! test -f stop; do
    dd if=/dev/vda5 of=/dev/null bs=1M count=384 status=none || exit 1
    echo pass >> reads
    sleep 2
done) &
reader=$!
while ! test -f stop; do sleep 2; sample >> samples; done
wait "$reader"
umount pages
touch finished
'''


def prepare(arch, directory, out, source, candidate):
    package = candidate['package']
    rescue = package / 'media' / arch / 'managed-alpha-rescue.img'
    entries = json.loads((package / 'release-index.json').read_bytes())['artifacts']
    entry, = [e for e in entries if e['path'] == rescue.relative_to(package).as_posix()]
    require(candidate['sha'](rescue) == entry['sha256'], 'Rescue identity')
    disk = directory / (out.name + '.qcow2')
    require(source.is_file() and not source.stat().st_mode & 0o222 and not disk.exists(), 'Frozen source and new disk')
    subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',source,disk], check=True)
    out.mkdir()
    with tempfile.TemporaryDirectory(dir=directory) as tmp:
        control['prepare_serial_fixture'](arch,disk,out,rescue,arch,'raw',Path(tmp))
    disk.chmod(0o400)


def restore_boot(g):
    g.send("stty -echo; echo PRESSURE_''CONSOLE_READY")
    g.wait('PRESSURE_CONSOLE_READY', timeout=60)
    check(g, 'cd /boot-state/grub; sha256sum -c retention-checksum; mv original-retention.cfg grub.cfg; '
          'test "$(sha256sum grub.cfg | cut -c1-64)" = "$(cut -c1-64 retention-checksum)"; '
          'rm retention-checksum; sync; grep -q systemd.debug_shell= /proc/cmdline')


def stress(ui, version='1.3.12'):
    g = ui.guest
    code = base64.b64encode(worker.encode()).decode()
    before = memory['snapshot'](ui, version)
    check(g, f'mkdir -p /run/pressure-test/pages; cd /run/pressure-test; echo {code} | base64 -d > worker.sh; '
          'sh worker.sh </dev/null >worker.log 2>&1 &')
    check(g, 'cd /run/pressure-test; i=0; until test -s samples && test -f ready; do sleep 1; i=$((i+1)); test "$i" -lt 90; done')
    started = time.monotonic()
    ui.event('PAGE id=1', lambda: chord(ui.q,'ctrl','1'))
    timings = []
    for offset, (filename, content) in zip((0, 85, 165), memory['notes'].items()):
        time.sleep(max(0, started + offset - time.monotonic()))
        chord(ui.q,'ctrl','n')
        ui.type_text(filename)
        ui.q.key('tab')
        ui.type_text(content)
        begin = time.monotonic()
        ui.event('FILE_ACTION kind=5 ok=1', lambda: chord(ui.q,'ctrl','s'), timeout=10)
        save = time.monotonic()-begin
        chord(ui.q,'ctrl','f')
        ui.event(f'SEARCH bytes={len(filename)} matches=1', lambda: ui.type_text(filename))
        ui.q.key('ret')
        begin = time.monotonic()
        ui.event(f'DOCUMENT_OPEN bytes={len(content)}', lambda: ui.q.key('ret'), timeout=10)
        opened = time.monotonic()-begin
        require(content in ' '.join(ui.snap('pressure-'+filename[:-4]).split()), 'Incorrect preview under pressure')
        require(max(save,opened) <= 2, 'Files acknowledgement exceeded 2 seconds')
        timings.append(dict(file=filename, elapsed_s=round(begin-started,2), save_s=round(save,3), open_s=round(opened,3)))
        chord(ui.q, 'ctrl', 'f')
        ui.q.key('esc')
    # Both host and guest have to observe a full three-minute interval.
    time.sleep(max(0, started + 182 - time.monotonic()))
    check(g, """cd /run/pressure-test; until awk 'NR==1{a=$2}END{exit !($2-a>=180)}' samples; do sleep 1; done; touch stop; i=0; until test -f finished; do sleep 1; i=$((i+1)); test "$i" -lt 60; done; cat samples; echo HELD_MIB=$(cat held) READ_PASSES=$(wc -l < reads)""", timeout=110)
    trace=g.log.read_text()
    samples = [(float(t),int(a),int(s),int(o)) for t,a,s,o in re.findall(r'(?m)^SAMPLE ([\d.]+) (\d+) (\d+) (\d+)\s*$', trace)]
    held, passes = map(int, re.search(r'HELD_MIB=(\d+) READ_PASSES=\s*(\d+)',trace).groups())
    require(held >= 450 and passes >= 3 and len(samples) >= 30 and samples[-1][0]-samples[0][0] >= 180,
            'Sustained workload not established')
    require(max(b[0]-a[0] for a,b in zip(samples,samples[1:])) <= 10, 'Sampling gap')
    for offset in (0,60,120):
        window = [s for s in samples if offset <= s[0]-samples[0][0] <= offset+60]
        require(len(window)>=10 and window[-1][2]>window[0][2], 'Expected reclaim in each minute')
    available = [s[1]/1024 for s in samples]
    require(0 < min(available) <= max(available) <= 320 and samples[-1][3]==samples[0][3], 'Memory or OOM bounds')
    for filename,content in memory['notes'].items():
        digest = hashlib.sha256(content.encode()).hexdigest()
        check(g, f'cd /var/lib/zuno-user; echo "{digest}  {filename}" | sha256sum -c')
    ui.q.key('esc')
    after = memory['snapshot'](ui, version)
    require(after['available_kib']/1024 > max(available)+300, 'Memory did not recover after release')
    result = dict(held_mib=held, read_passes=passes, samples=len(samples), duration_s=round(samples[-1][0]-samples[0][0],2),
                  available_mib=[round(min(available),1),round(max(available),1)], baseline=before, released=after,
                  scanned_pages=samples[-1][2]-samples[0][2], timings=timings)
    (ui.out/'pressure.json').write_text(json.dumps(result,indent=2)+'\n')


def run(arch, attempt, *, version='1.3.12', candidate=release, location=None, source=None, signed=None):
    disk_root, report_root = location or (bulk, reports)
    source = source or session['bulk'] / arch / 'session-1.qcow2'
    signed = signed or session['authenticated_slot_b_digest'](arch)
    directory = disk_root/arch
    directory.mkdir(parents=True,exist_ok=True)
    out = report_root/arch
    out.mkdir(parents=True,exist_ok=True)
    parent=f'fixture-{attempt}'
    prepare(arch,directory,out/parent,source,candidate)
    for phase in ('load','reopen'):
        label=f'{phase}-{attempt}'
        def workflow(ui):
            if version == '1.3.16':
                info = ui.q.execute('query-memory-size-summary')
                cpus = len(ui.q.execute('query-cpus-fast'))
                require(info['base-memory'] == 2**30 and not info.get('plugged-memory') and cpus == 2,
                        'QEMU RAM and CPU configuration')
                (ui.out/'profile.json').write_text(json.dumps(dict(memory=info, vcpus=cpus), indent=2)+'\n')
            if phase=='load':
                stress(ui, version)
            else:
                ui.event('PAGE id=1', lambda: chord(ui.q,'ctrl','1'))
                memory['reopen'](ui)
        session['desktop']['exercise'](arch,'desktop',label,parent,'reboot',location=(disk_root,report_root), workflow=workflow,
                expected_version=version,expected_slot='B',memory_mib=1024,qa_serial_setup=restore_boot if phase=='load' else None)
        trace=(out/label/'boot.log').read_text().lower()
        require('reboot: power down' in trace and trace.count('grub_select slot=')==1 and trace.count('zuno_m8 login_active')==1 and
                not any(s in trace for s in ('health_failed','out of memory: killed process','oom-kill:','kernel panic','session_logout')),
                'Boot or session interruption')
        if phase=='reopen':
            require('systemd.debug_shell=' not in trace, 'Expected ordinary cold boot')
        parent=label
    root=session['retry']['rollback']['trial']['hash_root'](directory/(parent+'.qcow2'),directory,0,'B')
    require(root['bytes']==2**30 and root['partition_sha256']==signed,'Signed B partition')
    (out/parent/'result.json').write_text(json.dumps(dict(arch=arch,version=version,slot_B_sha256=signed,cold_reopen=list(memory['notes']),
        index_sha256=candidate['sha'](candidate['package']/'release-index.json')),indent=2)+'\n')
    print(arch,'passed sustained reclaim and ordinary cold reopen',flush=True)


def summarize(attempt, *, reports=reports, version='1.3.12', label='1.3.12 revision 2', date='8 December 2026', details=()):
    files = []
    lines = [f'Signed ZunoOS {label} • Sustained memory pressure',
             f'{date} • 2 vCPUs, 1 GiB, 1024x768 • No guest network', '']
    for arch in release['arches']:
        for phase in ('fixture', 'load', 'reopen'):
            folder = reports / arch / f'{phase}-{attempt}'
            files.extend(p for p in folder.iterdir() if p.is_file())
        outcome = json.loads((folder / 'result.json').read_bytes())
        load = json.loads((reports / arch / f'load-{attempt}' / 'pressure.json').read_bytes())
        require(outcome['arch'] == arch and outcome['version'] == version
                and outcome['cold_reopen'] == list(memory['notes']), 'Cold-boot receipt')
        for filename, content in memory['notes'].items():
            for preview in (folder / filename, reports / arch / f'load-{attempt}' / ('pressure-' + filename)):
                require(content in preview.read_text().splitlines(), f'{arch} preview mismatch in {preview.name}')
        saves = [t['save_s'] for t in load['timings']]
        opens = [t['open_s'] for t in load['timings']]
        low, high = load['available_mib']
        lines.extend([f'{arch} QEMU • PASS',
            f'  Held {load["held_mib"]} MiB of tmpfs pages for {load["duration_s"]:.2f} seconds. '
            f'{load["read_passes"]} completed buffered reads of 384 MiB.',
            f'  Guest MemAvailable: baseline {load["baseline"]["available_kib"]/1024:.1f} MiB, '
            f'under load {low:.1f}–{high:.1f} MiB, after release {load["released"]["available_kib"]/1024:.1f} MiB.',
            f'  {load["samples"]} samples recorded {load["scanned_pages"]} pages scanned for reclaim. No increase in OOM kills.',
            f'  Save acknowledgements (s): {saves}. Open acknowledgements (s): {opens}.',
            f'  Final full slot B SHA-256: {outcome["slot_B_sha256"]}', ''])
    lines.extend(['Method and acceptance',
        f'Disposable disks booted authenticated {version} slot B with one temporary QA serial console to run the',
        'guest load generator. The original GRUB configuration was restored before the workload. In each',
        'guest, tmpfs held resident memory while buffered reads of slot B cycled through the page cache.',
        'The kernel had to scan pages in each of three consecutive minutes. MemAvailable had to stay below',
        '320 MiB at every sample, and the kernel OOM kill counter could not increase.',
        'At the beginning, middle and end, the signed-in user typed, saved, searched for and opened a',
        'different note in Files. Save and open acknowledgements each had a 2-second limit, measured from',
        'the host key command to the guest UI event. The times include QEMU and test polling overhead.',
        'All three previews matched during pressure. After release, each file matched its expected SHA-256.',
        'A separate ordinary cold boot reopened all three notes with their expected text and lengths.',
        'All final slot B partitions matched the verified source readbacks. Both guests shut down cleanly.',
        'These results cover the three-note workload. Physical ARM64 testing and Beta admission remain pending.',
        '', 'Release-index SHA-256  '+outcome['index_sha256']])
    lines.extend(details)
    report = reports/'Verified-results.txt'
    report.write_text('\n'.join(lines)+'\n')
    files.append(report)
    manifest = reports/'Evidence-SHA256SUMS'
    manifest.write_text(''.join(f"{release['sha'](p)}  {p.relative_to(reports)}\n" for p in sorted(files)))
    subprocess.run(['shasum','-a','256','--quiet','-c',manifest.name], cwd=reports, check=True)
    print('\n'.join(lines[:16]))
    print(f'{len(files)} evidence files verified')


if __name__=='__main__':
    os.umask(0o077)
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('arch',choices=['arm64','amd64','summarize'])
    p.add_argument('attempt',type=int)
    args=p.parse_args()
    if args.arch=='summarize':
        summarize(args.attempt)
    else:
        run(args.arch,args.attempt)
