#!/usr/bin/env python3
"""Build report content only after rechecking the full accepted evidence."""
import json
from pathlib import Path
import statistics
from audit_graphics import check
from test_graphics import REPO

E=REPO/'evidence/m3'
LABEL={'amd64':'x86-64','arm64':'ARM64'}


def report():
    records,summary=check(E)
    audit=json.loads((E/'audit.json').read_text())
    assert audit['tampered_record_rejected'] and audit['corrupt_png_rejected']
    images={a:json.loads((E/f'{a}-image-audit.json').read_text()) for a in LABEL}
    baseline=json.loads((REPO/'evidence/m2/summary.json').read_text())
    normal=[r for r in records if not r['fault']]
    def med(a,k): return summary[a][k]['median']
    def span(a,k):
        v=summary[a][k]; return f"{v['min']:.2f} to {v['max']:.2f}"
    def table(headers,rows,widths): return ('table',headers,rows,widths)
    def p(t): return ('p',t)
    def h(t): return ('h',t)
    pages=[]
    pages.append(('ZunoOS M3 Graphics Verification',[
        ('subtitle','Native Wayland graphics on x86 64 and ARM64'),
        p('12 November 2026 | Verified virtual-machine results'),
        p('M3 passes for the ZunoOS graphics preview on both architectures. Six measured boots verify a visible native surface, keyboard and pointer actions, bounded redraws, settled memory and clean logout. Two additional boots verify cleanup after forced compositor failure. This accepts the graphics foundation, not a desktop OS release.'),
        h('Headline results'),
        p('Medians across three measured boots per architecture. Each RAM value is the median of three snapshots within that phase.'),
        table(['Architecture','Idle RAM MiB','After input MiB','First frame seconds'],[
            [LABEL[a],f"{med(a,'idle_memory_mib'):.2f}",f"{med(a,'warm_idle_memory_mib'):.2f}",f"{med(a,'frame_seconds'):.2f}"] for a in LABEL],[1.15,1.75,1.8,2.0]),
        p('RAM is the Linux estimate (MemTotal minus MemAvailable) / 1024, excluding guest-reserved RAM. First frame means the first Wayland frame callback measured from guest boot; it is not a physical presentation timestamp or a firmware-to-desktop measurement.'),
        h('Observed ranges'),
        p('; '.join(f"{LABEL[a]}: idle {span(a,'idle_memory_mib')} MiB, after input {span(a,'warm_idle_memory_mib')} MiB, first frame {span(a,'frame_seconds')} seconds" for a in LABEL)+'.'),
        h('Acceptance scope'),
        p('QEMU TCG software emulation, two virtual CPUs, 1024 MiB RAM and a 1024 x 768 virtual display. The suite includes 36 RAM snapshots in normal boots, six snapshots in the separate failure boots and 12 verified scanouts. Two warm-up boots are excluded. Physical machines, accelerated GPU performance, Windows applications and mobile behavior remain unverified.'),
    ]))
    pages.append(('1 The verified graphics session',[
        ('image',E/'arm64-run1-after.png','ARM64 measured run 1 after real keyboard and pointer input'),
        p('The supplied ZunoOS symbol appears in the native C++ surface. The scanout above comes from the guest virtio GPU through DRM/KMS and Weston; it is not a host-rendered mockup.'),
        h('Interaction'),
        p('Clicking the card or pressing Space changes its visible state. The tests deliver 21 actions per measured boot through QEMU virtual input devices, then verify changed screen pixels in the control itself. Logout is tested by pointer, Escape and Tab followed by Enter. The surface has a visible cursor and keyboard focus indication.'),
        h('Process boundary'),
        p('Weston 14.0.2 uses the kiosk shell and Pixman renderer. It and the C++20 client run as the locked zuno user. seatd 0.9.1 brokers privileged seat access, and systemd supervises the session. Xwayland and a full desktop environment are not enabled. Rust provides the dependency-free artifact verifier.'),
    ]))
    occupied={a:images[a]['filesystem_occupied_bytes']/1048576 for a in LABEL}
    pages.append(('2 Memory and disk footprint',[
        table(['Metric','x86-64','ARM64'],[
            ['Occupied ext4 MiB',*[f'{occupied[a]:.2f}' for a in LABEL]],
            ['Allocated image MiB',*[f"{images[a]['filesystem_bytes']/1048576:.0f}" for a in LABEL]],
            ['Installed Debian packages',*[images[a]['package_count'] for a in LABEL]],
            ['First party executable KiB',*[f"{images[a]['session_binary_bytes']/1024:.2f}" for a in LABEL]],
            ['Readable process PSS MiB',*[f"{med(a,'pss_mib'):.2f}" for a in LABEL]],
            ['Configured RAM minus available MiB',*[f"{med(a,'configured_minus_available_mib'):.2f}" for a in LABEL]],
            ['M2 console RAM estimate MiB',*[f"{baseline[a]['idle_memory_mib']['median']:.2f}" for a in LABEL]],
            ['M3 minus M2 RAM estimate MiB',*[f"{med(a,'idle_memory_mib')-baseline[a]['idle_memory_mib']['median']:+.2f}" for a in LABEL]],
        ],[3.5,1.6,1.6]),
        h('Interpreting memory'),
        p('Configured RAM minus available also counts the difference between the assigned 1024 MiB and Linux MemTotal. PSS sums readable process smaps_rollup entries after the initial RAM window; it is a diagnostic subset, not whole-system RAM. Cache, shared pages, kernel structures and PSS overlap and must not be added together. CPU figures include idle plus I/O-wait ticks, not energy measurements.'),
        h('Keeping the running session small'),
        p('The surface blocks in Wayland dispatch while idle and draws only when content or geometry changes. Each normal boot has one idle surface draw and at most two reusable surface buffers plus a small immutable cursor. Compiler roots are separate from runtime roots. Audits confirm that compilers, development tools, Xwayland and full desktop packages are absent from the images.'),
        h('Dependency cost'),
        p('The stock Debian Weston dependency closure includes unused backend and multimedia libraries, including FreeRDP/FFmpeg and Mesa components. Those packages remain intact on disk. No remote-desktop, multimedia or audio server is started by this preview. A narrower upstream component build is a later footprint optimization. Occupied ext4 includes filesystem metadata; the 1536 MiB allocation is a development fixture size, not a minimum installation requirement.'),
        p('M2 used a console device graph; M3 adds graphics and USB input. The difference above is an observed prototype comparison, not an isolated causal measurement of compositor overhead. Three boots give a range, not a confidence interval or tail-latency estimate.'),
    ]))
    drift=max(max(s['ram_mib'] for s in phase)-min(s['ram_mib'] for s in phase) for r in normal for phase in [r['samples'],r['warm_samples']])
    growth=max(r['warm_idle_memory_mib']-r['idle_memory_mib'] for r in normal)
    pages.append(('3 Individual runs and verification',[
        table(['Target','Run','Logout','Frame s','Idle MiB','After input MiB'],[
            [LABEL[r['arch']],r['label'][-1],r['logout'],f"{r['frame_seconds']:.3f}",f"{r['idle_memory_mib']:.3f}",f"{r['warm_idle_memory_mib']:.3f}"] for r in normal],[.85,.45,1.1,.95,1.55,1.8]),
        p(f'The largest within-phase RAM range was {drift:.2f} MiB, below the preset 5 MiB gate. The largest post-input increase was {growth:.2f} MiB, below the 16 MiB gate. Each phase also passed the 500 MiB RAM and 95 percent CPU-idle gates; readable-process PSS stayed below 250 MiB.'),
        p('; '.join(f"{LABEL[a]} median CPU idle plus I/O wait: {med(a,'guest_idle_percent'):.2f} percent before input and {med(a,'warm_guest_idle_percent'):.2f} percent afterward" for a in LABEL)+'.'),
        h('Failure containment'),
        table(['Target','Injected failure','Verified result'],[[LABEL[a],'Compositor SIGKILL','Result signal; no client, compositor or socket remains'] for a in LABEL],[1.1,1.8,3.8]),
        p('A failed service result is expected in these two fault boots. Normal logout returns a successful inactive service. Automatic restart is disabled, preventing logout or failure from becoming an uncontrolled respawn loop. No authenticated relogin or restart UI is accepted in M3.'),
        h('Automated checks'),
        p('Eight Rust tests, nine retained M2 analysis tests and 24 graphics analysis tests pass. The C++ client compiles for both targets with warnings treated as errors. Rust formatting and Clippy pass. The final evidence audit re-derives every record from its closed serial log, verifies all 12 scanout pixel hashes and rejects a modified RAM result and a corrupt PNG.'),
        p('The six measured boots contain 126 delivered input actions. Images pass positive boot-time filesystem checks and read-only offline checks. Normal runs have no failed system units at the measured checkpoint. A successful short suite does not establish absence of all bugs or long-duration leak freedom.'),
    ]))
    pages.append(('4 Issues resolved',[
        h('Graphics and input initialization'),
        p('Early ARM64 pilots found no DRM device, then no evdev input nodes. The drivers were present and manual loading created the devices. The QEMU profile now explicitly loads virtio_gpu, evdev and usbhid. Device ordering also needed custom udev systemd tags and stable aliases for the USB keyboard/tablet; ordinary DRM and input nodes were not exposed as the required device units by the default rules. Final boots verify this combined initialization path on both targets.'),
        h('Unnecessary activation redraw'),
        p('A configure event that only changed activation state marked an unchanged surface dirty. The client now redraws for its initial configure or changed geometry. All accepted idle windows show exactly one surface draw. Input reuses at most two buffers; Tab focus can add one intentional redraw before Enter logout.'),
        h('Font cache permissions'),
        p('The read-only system and protected home directory left Fontconfig without a writable cache. A private systemd-managed cache directory is now the only persistent writable cache location added for this session. The final cohort contains no Fontconfig cache errors.'),
        h('Build source consistency'),
        p('Editing a long-running shell build through the shared directory produced a syntax error after an intermediate BUILD_OK message. That attempt is excluded. The frozen-build wrapper stages source/configuration/assets before execution. Both accepted images were freshly rebuilt through it and audited against the current production files. Read-only image inspection uses noload to avoid changing filesystem metadata or invalidating hashes.'),
        h('Evidence integrity'),
        p('The parser removes journal console prefixes before validating full samples. Input completion uses an action counter, so permitted frame coalescing cannot falsely fail a fast input test. The runner stops QEMU before hashing its final serial stream, including any termination line. Fault validation permits only the expected Wayland disconnect after the explicit SIGKILL marker; other errors still fail.'),
        p('Development failures and pilots remain in evidence/m3-development and are excluded from the accepted statistics. Build warnings about chroot service tooling and the builder keyring inference are retained; they are not described as runtime results. Final boot claims are grounded in the accepted logs and image audits.'),
    ]))
    commit=(E/'source-commit.txt').read_text().strip()
    pages.append(('5 Measurement and reproduction',[
        p('After excluded warm-ups, the sequential suite alternates three measured boots per architecture. Each waits 60 seconds after readiness, takes three RAM/CPU snapshots five seconds apart, then scans PSS. After 21 input actions, a ten-second wait precedes three further snapshots. Before/after scanouts and logout complete each normal test.'),
        p('Host: Apple M2 Max, 12 logical CPUs, 32 GiB RAM, QEMU 11.1.2. x86-64 uses q35/CPU max; ARM64 uses virt/cortex-a72. Both use TCG, two vCPUs, 1024 MiB, virtio GPU/block, USB keyboard/tablet and no network. Direct kernel/initramfs loading and snapshot disks are used. The builder was powered off before testing.'),
        p('Checksum reads warm host caches before every boot. Other host workloads are uncontrolled; load averages are recorded. Host detection includes QEMU launch and 100 ms polling. Guest callbacks do not establish physical presentation, power-on latency, power consumption or battery life.'),
        h('Reproduction commands'),
        p('Inside the disposable Linux builder, repeat these commands for arm64 and amd64. Use fresh output directories and export the five manifest payloads plus SHA256SUMS to build/m3-verified-ARCH.'),
        ('code','sh scripts/run-frozen-build.sh compile ARCH\nsh scripts/run-frozen-build.sh image ARCH /var/tmp/zuno-m3-final-ARCH\nsh scripts/audit-graphics-image.sh ARCH'),
        p('After verifying the exports and stopping the builder, run on the host with both QEMU targets and the Rust release verifier available. Use a new evidence directory.'),
        ('code','cargo build --release --locked\nmkdir evidence/m3-repeat\ncp build/m3-verified-amd64/SHA256SUMS evidence/m3-repeat/amd64-image-SHA256SUMS\ncp build/m3-verified-arm64/SHA256SUMS evidence/m3-repeat/arm64-image-SHA256SUMS\npython3 scripts/run-graphics-suite.py evidence/m3-repeat\npython3 scripts/audit_graphics.py evidence/m3-repeat --self-test'),
        h('Provenance and limits'),
        p(f'Runner source commit: {commit}. Evidence includes frozen input manifests, binary/source hashes, package inventories, logs, scanouts, JSON, CSV and the executed runner. Analysis tools are separate from image inputs. Image audits byte-compare the client, service, collector, module/udev policy and supplied branding with their sources.'),
        p('Native x86-64/ARM64 parity is accepted only for the documented virtual devices. Physical hardware, acceleration, hotplug, multiple windows, accessibility, Qt, text entry/IME, clipboard, touch/rotation, suspend, authenticated login, Windows apps and real mobile devices remain later gates. The QEMU device policy is not a generic hardware policy.'),
        p('Frozen inputs do not establish bit-for-bit image reproducibility. Exact tested package versions come from the archived Debian snapshot inventories.'),
        ('reference','Running Weston','https://wayland.pages.freedesktop.org/weston/toc/running-weston.html'),
        ('reference','Weston kiosk shell','https://wayland.pages.freedesktop.org/weston/toc/kiosk-shell.html'),
        ('reference','Wayland core protocol','https://wayland.freedesktop.org/docs/html/apa.html'),
    ]))
    return pages


def markdown(pages):
    parts=[]
    for index,(title,blocks) in enumerate(pages):
        parts.append(('# ' if index==0 else '## ')+title+'\n')
        for block in blocks:
            kind=block[0]
            if kind=='table':
                parts.append('| '+' | '.join(map(str,block[1]))+' |\n| '+' | '.join(['---']*len(block[1]))+' |')
                parts.extend('| '+' | '.join(map(str,row))+' |' for row in block[2]); parts.append('')
            elif kind=='image': parts.append(f'![{block[2]}](../evidence/m3/{block[1].name})\n')
            elif kind=='code': parts.append('```sh\n'+block[1]+'\n```\n')
            elif kind=='reference': parts.append(f'[{block[1]}]({block[2]})\n')
            else: parts.append(('### ' if kind=='h' else '')+block[1]+'\n')
    return '\n'.join(parts)


if __name__=='__main__':
    text=markdown(report())
    (REPO/'docs/M3-report.md').write_text(text)
    path=REPO.parent/'ZunoOS_M3_Verified_Results.md'
    path.write_text(text.replace('../evidence/m3/','zunoos/evidence/m3/'))
    print(path)
