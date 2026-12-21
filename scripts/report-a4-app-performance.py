"""Audit the signed-candidate samples and publish medians plus individual observations."""
import hashlib
import json
import subprocess
import runpy
import configparser
from pathlib import Path
from statistics import median

from PIL import Image

build = (Path(__file__).resolve().parents[1]/'build').resolve()
out = build/'a4-app-performance-r1'
signed = build/'a4-uninstall-ab-r1'


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def summarize(values):
    return dict(median=round(median(values),3),low=round(min(values),3),high=round(max(values),3))


def publish():
    recognize=runpy.run_path(str(Path(__file__).with_name('test-a4-app-performance.py')))['recognize']
    measurements=[]
    lines=['ZunoOS Managed Alpha 1.3.10 — QEMU application measurements','',
           'Three independent guest boots per application and architecture. Each boot supplied',
           'one cold launch and one repeat launch. Results below are medians; raw values follow.','',
           'Profile                 Desktop idle    App-open quiet   Added RAM     Cold      Repeat']
    specs=read(signed/'signed-bundle-verification.json')['architectures']
    public=build/'a33-managed-alpha-r1/public/update'
    openssl='/opt/homebrew/opt/openssl@3/bin/openssl'
    request=signed/'Offline-Signing/signing-request.json'
    assert sha(request)=='8d0670505d57baab917840f6bd28193cd8d8902e2544a0668a65a1e9cbb86791'
    enrollment=read(request)
    leaf=subprocess.check_output([openssl,'x509','-in',public/'leaf.pem','-outform','DER'])
    assert hashlib.sha256(leaf).hexdigest()==enrollment['leaf_der_sha256']['update']
    subprocess.run([openssl,'verify','-x509_strict','-check_ss_sig','-crl_check','-trusted',public/'ca.pem','-CRLfile',public/'crl.pem',public/'leaf.pem'],check=True)
    for arch in ('amd64','arm64'):
        doc=signed/arch/'update-manifest.raucm'
        decoded=subprocess.check_output([openssl,'cms','-verify','-binary','-inform','DER','-nointern','-purpose','any',
            '-CAfile',public/'ca.pem','-certfile',public/'leaf.pem','-in',signed/'public-signatures'/(arch+'-update.cms')])
        assert decoded==doc.read_bytes() and sha(doc)==enrollment['inputs'][arch+'-update-manifest.raucm']
        manifest=configparser.ConfigParser()
        manifest.read(doc)
        assert manifest['image.rootfs']['sha256']==sha(signed/arch/'root.squashfs')
    groups=[('amd64','7zip'),('amd64','notepad'),('arm64','notepad')]
    for arch,app in groups:
        cases=[]
        inputs=(out/arch/app).glob('boot-*/receipt.json')
        for path in sorted(inputs):
            r=read(path)
            if not r.get('root_verified_after_timing'): continue
            assert (r['version'], r['slot'], r['architecture'], r['app'])==('1.3.10','B',arch,app)
            assert r['cms_sha256']==specs[arch]['cms_sha256']==sha(signed/'public-signatures'/(arch+'-update.cms'))
            assert r['root_sha256']==read(signed/'kit-preflight.json')['architectures'][arch]['candidate_root_sha256']
            rt=read(path.parent/'runtime.json')
            assert rt==r['runtime'] and rt['slot']=='B' and rt['physical_ARM64']=='pending'
            assert sha(path.parent/'desktop.serial.log')==rt['serial_sha256']
            cold,repeat=(r['measurements'][s] for s in ('cold','repeat'))
            assert cold['app_pid']!=repeat['app_pid']
            ready_hashes={}
            note_case, = [v for v in read(signed/'verified-results.json')['tests'] if (v['architecture'],v['app'],v['choice'])==(arch,app,'keep')]
            reference=note_case['note'] if app=='notepad' else 'welcome.txt'
            for label,m in r['measurements'].items():
                assert 0<=m['preceding_negative_s']<m['click_to_visible_s']
                frame=path.parent/(label+'-ready.png')
                ready_hashes[label]=sha(frame)
                with Image.open(frame) as img:
                    assert img.size==(1024,768) and recognize(img.convert('RGB'),app=='notepad',reference)
            open_windows=[('cold',cold['idle']),('repeat',repeat['idle'])]
            open_windows += [(f'settling-{i+1}',x) for i,x in enumerate(r.get('settling',[]))]
            quiet=next(((label,window) for label,window in open_windows if window['busy_pct']<=10),None)
            assert r['desktop_idle']['busy_pct']<=10
            for idle in [r['desktop_idle']]+[w for _,w in open_windows]:
                samples=idle['samples']
                assert len(samples)==7 and all(s['used_mib']==(s['total_kib']-s['available_kib'])/1024 for s in samples)
                assert median(s['used_mib'] for s in samples)==idle['median_used_mib']
            cases.append(dict(evidence=str(path.parent.relative_to(out)),boot_id=r['boot_id'],ready_png_sha256=ready_hashes,
                              desktop_mib=r['desktop_idle']['median_used_mib'],
                              open_mib=cold['idle']['median_used_mib'],repeat_open_mib=repeat['idle']['median_used_mib'],
                              quiet_open_mib=quiet[1]['median_used_mib'] if quiet else None,
                              quiet_open_phase=quiet[0] if quiet else None,
                              quiet_added_mib=quiet[1]['median_used_mib']-r['desktop_idle']['median_used_mib'] if quiet else None,
                              background_busy_pct=[round(w['busy_pct'],2) for _,w in open_windows],
                              cold_s=cold['click_to_visible_s'],repeat_s=repeat['click_to_visible_s'],
                              max_sampling_gap_s=max(m['click_to_visible_s']-m['preceding_negative_s'] for m in (cold,repeat)),
                              idle_busy_pct=[round(d['busy_pct'],2) for d in (r['desktop_idle'],cold['idle'],repeat['idle'])],
                              max_swap_used_kib=max(s['swap_used_kib'] for d in [r['desktop_idle']]+[w for _,w in open_windows] for s in d['samples']),
                              serial_sha256=rt['serial_sha256'], receipt_sha256=sha(path)))
        assert len(cases)==len({c['boot_id'] for c in cases})==3,(arch,app,len(cases))
        stats={key:summarize([c[key] for c in cases]) for key in ('desktop_mib','open_mib','repeat_open_mib','cold_s','repeat_s')}
        quiet_cases=[c for c in cases if c['quiet_open_mib'] is not None]
        for key in ('quiet_open_mib','quiet_added_mib'):
            stats[key]=summarize([c[key] for c in quiet_cases]) if quiet_cases else dict(median=None,low=None,high=None)
        measurements.append(dict(quiet_boots=len(quiet_cases),architecture=arch,app=app,guest_mib=rt['guest_memory_mib'],vcpus=rt['guest_vcpus'],
                                 root_sha256=r['root_sha256'],cms_sha256=r['cms_sha256'],
                                 statistics=stats,boots=cases,qemu_version=rt['qemu_version'],runtime_pack_sha256=sha(Path(r['runtime_pack']))))
        d={key:val['median'] for key,val in stats.items()}
        open_ram='unsettled' if not quiet_cases else f"{d['quiet_open_mib']:.1f} MiB"
        added='unsettled' if not quiet_cases else f"{d['quiet_added_mib']:+.1f} MiB"
        lines.append(f"{arch+' '+app:23} {d['desktop_mib']:7.1f} MiB    {open_ram:>11}   {added:>10}   {d['cold_s']:7.2f}s  {d['repeat_s']:7.2f}s")
    lines+=['','Clock and RAM definitions','',
            'Cold starts at the launcher button press on a freshly booted guest with the runtime',
            'and app inactive. Repeat uses the same launcher, boot and disk caches with the old',
            'app process gone. 7-Zip File Manager exited and its launch service stopped. Android',
            'Notepad was force-stopped while the Android service remained running. A new process',
            'was verified on each repeat. The host filesystem cache was not flushed.',
            'The clock stops at the first QEMU screen capture that displays the populated workspace',
            '(welcome.txt in 7-Zip or the known saved note in Notepad). OCR confirms the captured',
            'frame. The JSON records the preceding negative observation to bound sampling delay.',
            'Idle RAM is whole-guest MemTotal minus MemAvailable, including the optional runtime.',
            'After a 15-second settling interval, seven samples were taken two guest seconds apart.',
            'App-open quiet uses the first no-input interval at or below 10% aggregate guest CPU',
            'busy on each boot. The added RAM is the paired difference against desktop idle.',
            'Additional quiet-window checks, when needed, occur after repeat launch timing.',
            'A boot that did not yield a quiet interval contributes timing and no-input RAM only.',
            'Boot-level values are summarized by their median. Repeat memory use, CPU busy',
            'fraction and swap usage are available in the data. Host QEMU memory is excluded.',
            'Benchmarks ran sequentially at 1024 × 768. x86-64 used TCG; ARM64 used HVF.',
            '7-Zip used 2 vCPUs / 1,536 MiB; Notepad used 4 / 4,096 on x86-64 and 2 / 3,072 on ARM64.',
            'Physical ARM64 testing is pending.','','Individual observations']
    for row in measurements:
        lines+=['',row['architecture']+' '+row['app']+f" — quiet app-open window on {row['quiet_boots']}/3 boots"]
        for c in row['boots']:
            quiet = (f"{c['quiet_open_mib']:.1f} MiB at {c['quiet_open_phase']}"
                     if c['quiet_open_phase'] else 'no qualifying interval')
            lines.append(f"{c['evidence']}   cold {c['cold_s']:.2f}s   repeat {c['repeat_s']:.2f}s   desktop {c['desktop_mib']:.1f} MiB   open {c['open_mib']:.1f} MiB")
            lines.append(f"  Quiet open: {quiet}. Guest CPU busy, by open interval (%): " +
                         ', '.join(str(pct) for pct in c['background_busy_pct']))
    lines+=['', 'An initial 7-Zip calibration run missed the reopened window after its position',
            'changed. The benchmark now tracks the window before reading the file row.',
            'Only complete runs with post-timing root verification are included.',
            'Raw measurements, screen captures, serial logs and reports are on Macintosh HD2.',
            'The disposable guest overlays are on Seagate.']
    (out/'verified-results.json').write_text(json.dumps(dict(version='1.3.10',slot='B',physical_ARM64='pending',profiles=measurements),indent=2)+'\n')
    (out/'Verification.txt').write_text('\n'.join(lines)+'\n')


if __name__=='__main__':
    publish()
