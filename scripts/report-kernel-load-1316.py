"""Recheck the saved evidence, record findings and verify the HD2 manifest."""
import json,os,subprocess,runpy,sys
from pathlib import Path
scripts=Path(__file__).resolve().parent
tests=runpy.run_path(str(scripts/'test-kernel-load-1316.py'))
verify=tests['c']
aux=verify['aux']
load,st,out,arch,logs,read,require,signed,folder=(aux[k] for k in ('load','st','out','arch','logs','read','require','signed','folder'))
sha=st['sha']

def render(data):
    lines=['ZunoOS 1.3.16 Managed Alpha    |    x86-64 kernel stability    |    13 December 2026',
           'Signed slot B, QEMU TCG, four vCPUs, 4096 MiB, Android Notepad','',
           'PASS for these three independent mixed-load runs and one normal cold boot.',
           'No panic, Oops, lockup, Android startup deadline, I/O mismatch or OOM kill',
           'was observed. The earlier 1.3.15 pre-signing panic remains unresolved.',
           'Physical ARM64 testing is pending. This test does not qualify a Beta release.','',
           'Results by trial']
    trials=data['trials']
    for name,entry in trials.items():
        r=entry['load']
        t=entry['timing']
        lines.extend([f"{name}  {r['seconds']:.2f} s under load, {r['io_passes']} successful read/write cycles",
            f"  Guest vda reads {r['vda_read_mib']:.2f} MiB, writes {r['vda_written_mib']:.2f} MiB.",
            f"  Byte-verified writes {r['verified_mib']} MiB. Longest interval between cycles or boundary {r['longest_io_gap_s']} s.",
            f"  Resident load allocation {r['held_mib'][0]}–{r['held_mib'][1]} MiB. MemAvailable {r['available_mib'][0]}–{r['available_mib'][1]} MiB.",
            f"  {r['samples']} active samples, {r['pages_scanned']:,} page scans, {r['oom_kills']} OOM kills.",
            f"  Install request to Android readiness {t['ready_s']:.3f} s, to registration {t['installed_s']:.3f} s.",
            f"  Launcher request to launch marker {t['open_s']:.3f} s with Android already running.",''])
    total=data['totals']
    lines.extend([f"Combined guest load time {total['seconds']:.2f} s across three separate boots.",
        f"Guest vda reads {total['vda_read_mib']/1024:.3f} GiB, writes {total['vda_written_mib']/1024:.3f} GiB.",
        f"{total['io_passes']} byte comparisons covered {total['verified_mib']} MiB of flushed random writes.",
        f"Reclaim and completed disk cycles observed in {total['active_minutes']} of {total['full_minutes']} complete guest minutes.",
        f"Normal cold launch from the last disk took {data['cold']['timing']['open_s']:.3f} guest seconds to APK_LAUNCHED.",
        'The cold boot log contains Weston input debounce warnings. The reading pane',
        'was initially empty and populated after selection within the normal test limit.',
        'The pointer obscured part of the list in the full-window OCR. The isolated',
        'reading pane and visual inspection both showed the exact note.','',
        'Procedure and scope',
        'The public update signature, signed manifest and earlier evidence were checked.',
        'Each loaded run used its own disposable child of the same frozen test disk on',
        'Seagate. A one-boot QA serial console started a temporary guest worker. The',
        'original boot configuration was restored before applying load. Android was',
        'installed from Files and launched from the new icon under load. The text',
        '"maple river west" was saved in tablet layout. All guests powered down cleanly.',
        'A normal cold boot used a child of the third disk without the QA console.',
        'Signed rescue checked the four databases read-only. SQLite integrity and note',
        'content passed on each. Timestamps differ across independent saves. The last',
        'note and its metadata matched exactly before and after the ordinary cold boot.',
        'The full B partition and signed payload prefix matched on all four disks.',
        'Full B SHA-256  '+data['root']['partition_sha256'],
        'Payload SHA-256  '+data['root']['prefix_sha256'],'',
        'The workload touched tmpfs pages, then adjusted its allocation by 128 MiB',
        'as guest memory changed. Per cycle it read 64 MiB buffered and 16 MiB direct',
        'from rotating read-only ranges of B. A new file in encrypted /state was',
        'overwritten with 2 MiB of random bytes, flushed, read with direct I/O and',
        'compared to the source. The worker paused two seconds between cycles.',
        'Guest /proc/diskstats counts include other guest activity. These values do',
        'not measure physical drive throughput. Page scans may revisit the same page.',
        'Minute-level evidence, script hashes and negative controls are in Results.json.',
        'Samples and pass numbers are in boot.log after launch. The first progress',
        'line from each stream is also printed before login and is counted once.','',
        'Limitations',
        'The earlier int3 occurred on a scheduler wakeup during page-read completion.',
        'This test stressed that workload without reproducing the failure. It cannot',
        'establish a cause or guarantee stability outside the observed windows.',
        'The signed kernel and Android image remain unchanged. Android service warnings',
        'also appear in the unloaded baseline. Audio, camera and accessibility behavior',
        'were not qualified here. This was an x86-64 QEMU test only.',
        'Seagate disks  '+str(load['bulk'])])
    return '\n'.join(lines)+'\n'

def report(labels):
    load['setup']()
    points=aux['targets'](labels)
    st['retry']['check_parent'](folder/'cold.qcow2',points[labels[-1]])
    trials={name:verify['validate'](name) for name in labels}
    cold=verify['validate']('cold')
    db=read(out/'audit.json')
    require(db['order']==labels+['cold'],'Audited drives')
    aux['check_records'](db['records'])
    audit=(out/'notepad-audit.log').read_text(errors='replace')
    require(audit.count('POINT_OPEN')==4 and 'reboot: Power down' in audit and
            not verify['fault'].search(audit),'Read-only audit')
    require({p.parent.name for p in out.rglob('boot.log')}==set(labels+['cold']),'Unclassified desktop run')
    expected=read(st['retry']['logs']/arch/'roots.json')['B']
    cfg=signed['config'](st['work']/arch/'update-manifest.raucm')
    require(expected['prefix_sha256']==cfg['image.rootfs']['sha256'],'Signed payload')
    for name in labels+['cold']:
        require(read(out/name/'root.json')==expected,'Slot B readback')
    names=['kernel-load-1316.py','kernel-load-1316.sh','audit-kernel-load-1316.py','check-kernel-load-1316.py',
           'test-kernel-load-1316.py','report-kernel-load-1316.py','audit-1314-fresh-apps.py','fresh-apps-ui.py',
           'check-1312-r2-pressure.py','stability-1316.py']
    minutes=[m for t in trials.values() for m in t['load']['minutes']]
    totals={key:round(sum(t['load'][key] for t in trials.values()),2) for key in
            ('seconds','io_passes','vda_read_mib','vda_written_mib','verified_mib','pages_scanned','oom_kills')}
    totals.update(full_minutes=len(minutes),active_minutes=sum(m['pgscan_delta']>0 and m['io_cycles']>0 for m in minutes))
    require(totals['active_minutes']==totals['full_minutes']>=21,'Per-minute load')
    data=dict(arch=arch,version='1.3.16',slot='B',trials=trials,cold=cold,totals=totals,
              historical_panic_resolved=False,physical_arm64='pending',root=expected,
              proof=signed['check_proof'](arch),prior_evidence=load['pin'],
              refused_controls=tests['controls'](labels[0]),scripts={n:sha(scripts/n) for n in names})
    (logs/'Results.json').write_text(json.dumps(data,indent=2)+'\n')
    (logs/'Verified-results.txt').write_text(render(data))
    sums=logs/'Evidence-SHA256SUMS'
    files=sorted(p for p in logs.rglob('*') if p.is_file() and not p.is_symlink() and p!=sums and p.name!='.DS_Store')
    sums.write_text(''.join(f'{sha(p)}  {p.relative_to(logs)}\n' for p in files))
    subprocess.run(['shasum','-a','256','--quiet','-c',sums.name],cwd=logs,check=True)
    print(totals,len(files),'files verified',sha(sums))

if __name__=='__main__':
    os.umask(0o077)
    report(sys.argv[1:])
