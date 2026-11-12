#!/usr/bin/env python3
import json,statistics
from test_native import REPO
from audit_native import check
E=REPO/'evidence/m4'; LABEL={'amd64':'x86-64','arm64':'ARM64'}

def report():
    rows,summary=check(E);audit=json.loads((E/'audit.json').read_text())
    assert audit['tampered_record_rejected'] and audit['corrupt_png_rejected']
    images={a:json.loads((E/f'{a}-image-audit.json').read_text()) for a in LABEL}
    m3=json.loads((REPO/'evidence/m3/summary.json').read_text())
    def med(a,k):return summary[a][k]['median']
    def p(s):return ('p',s)
    def h(s):return ('h',s)
    def t(headers,records,widths):return ('table',headers,records,widths)
    pages=[]
    pages.append(('ZunoOS M4 Native App Verification',[
        ('subtitle','Rust service and versioned IPC on x86 64 and ARM64'),
        p('12 November 2026 | Verified QEMU prototype results'),
        p('M4 passes on both architectures. A native C++ Settings app edits a preference owned by an independent, unprivileged Rust service over typed D-Bus IPC. Six measured boots verify valid and invalid requests, access control, visible state changes, responsive timeouts, service restart recovery and clean logout.'),
        h('Median results'),
        t(['Metric','x86-64','ARM64'],[
            ['Initial RAM estimate MiB',*[f"{med(a,'idle_memory_mib'):.2f}" for a in LABEL]],
            ['RAM after interaction MiB',*[f"{med(a,'warm_memory_mib'):.2f}" for a in LABEL]],
            ['RAM after recovery MiB',*[f"{med(a,'recovery_memory_mib'):.2f}" for a in LABEL]],
            ['Rust service PSS MiB',*[f"{med(a,'service_pss_mib'):.3f}" for a in LABEL]],
            ['GetState p95 round trip ms',*[f"{med(a,'latency_p95_us')/1000:.3f}" for a in LABEL]],
            ['First frame callback seconds',*[f"{med(a,'frame_seconds'):.2f}" for a in LABEL]],
        ],[3.5,1.6,1.6]),
        p('Three measured boots per architecture. Each RAM phase uses the median of three samples. Latency is the median of the three per-boot nearest-rank p95 values, each from 1000 sequential GetState calls on an authenticated connection. This is an emulator workload, not a physical-device latency guarantee.'),
        h('Accepted scope'),
        p('The cohort contains 54 RAM snapshots, 6000 timed calls, 132 successful GUI writes, 18 scanouts and six pause/crash recovery sequences. Two ordinary preview boots confirm that fault injection is disabled without the verification flag. Two full warm-ups are excluded from statistics.'),
        p('RAM means (MemTotal minus MemAvailable) / 1024 and excludes guest-reserved RAM. The reduced-motion value is an ephemeral preference API demonstration; persistence and system-wide animation behavior are not implemented. A complete desktop, Windows apps and mobile hardware remain later gates.'),
    ]))
    pages.append(('1 The native Settings app',[
        ('image',E/'arm64-run1-recovery.png','ARM64 measured run 1 after service crash recovery and a successful write'),
        p('This is a guest DRM/KMS scanout from the C++20 app, with the supplied ZunoOS symbol. The switch reflects a validated service reply, rather than an optimistic local toggle.'),
        h('Interaction and recovery'),
        p('Space or a pointer click requests a change. The app permits one pending call, integrates Wayland and D-Bus descriptors in one poll loop and has no permanent polling timer or worker thread. A configured 250 ms deadline bounds waiting for an unavailable service; scheduling can add delay. Keyboard focus and drawing remain active while the service is paused.'),
        h('Lifecycle'),
        p('A timed-out mutation may still execute. Retry reads the authoritative state; it does not repeat the mutation. On a stale revision or changed service instance, the app refreshes state before another explicit write. The measured app process survives the service crash. Pointer, Escape and Tab/Enter logout are tested on both targets.'),
    ]))
    pages.append(('2 IPC contract and process boundary',[
        p('The system-bus name and interface are org.zunoos.Platform1, at /org/zunoos/Platform1. The XML contract is in platform/org.zunoos.Platform1.xml and is available through standard D-Bus introspection.'),
        t(['Method','Input','Output'],[['Ping','empty','u version 1'],['GetState','empty','t epoch, u revision, b value'],['SetReducedMotion','b value, t epoch, u expected revision','t epoch, u revision, b value']],[1.7,2.5,2.5]),
        p('D-Bus t, u and b denote unsigned 64-bit, unsigned 32-bit and Boolean values. The standard Introspect method returns the XML as a string. Typed messages avoid a shared C++/Rust struct ABI.'),
        h('State consistency'),
        p('Each service instance obtains a nonzero random 64-bit epoch. Writes compare both epoch and revision before mutation. Same-value writes are idempotent; stale epochs, stale revisions and revision exhaustion have explicit errors. Restart resets the in-memory preference and changes the epoch, so an old client cannot silently apply a stale write to a new instance.'),
        h('Permissions'),
        p('The app and Weston run as the locked zuno user; the service runs as the separate locked zuno-platform account. D-Bus policy allows desktop calls and restricts ownership of the service name among unprivileged users to the service account. A third identity, zuno-denied, verifies denial of calls and name ownership, including attempts to address the service by its unique bus name. Root is trusted for administration and tests.'),
        h('Small implementation'),
        p('The Rust service has no third-party Rust crates. A small unsafe FFI bridge reuses the existing libdbus C API, with scoped message/connection ownership and exact signatures. The service blocks waiting for messages when idle. The C++ app reuses Wayland, Cairo and libdbus already present in M3. Neither a browser runtime nor a full desktop toolkit is introduced.'),
        p('Systemd applies a 32 MiB service memory ceiling, four-task limit, read-only system protection, private devices/tmp, protected homes, no new privileges and Unix-socket-only address families. These are bounded prototype controls, not certification of a hostile-application sandbox.'),
    ]))
    footprint=[]
    for label,fn in [('Occupied ext4 MiB',lambda a:f"{images[a]['filesystem_occupied_bytes']/1048576:.2f}"),('Allocated image MiB',lambda a:f"{images[a]['filesystem_bytes']/1048576:.0f}"),('Debian packages',lambda a:images[a]['package_count']),('C++ app executable KiB',lambda a:f"{images[a]['binaries']['zuno-settings']['bytes']/1024:.2f}"),('Rust service executable KiB',lambda a:f"{images[a]['binaries']['zuno-platform']['bytes']/1024:.2f}"),('Diagnostic CLI KiB',lambda a:f"{images[a]['binaries']['ipc-check']['bytes']/1024:.2f}"),('C++ app warm PSS MiB',lambda a:f"{med(a,'client_pss_mib'):.2f}"),('M4 minus M3 initial RAM MiB',lambda a:f"{med(a,'idle_memory_mib')-m3[a]['idle_memory_mib']['median']:+.2f}")]:
        footprint.append([label,*[fn(a) for a in LABEL]])
    max_growth=max(r['service_stress_growth_kib'] for r in rows)
    cpu_min=min(v for r in rows for v in r['cpu_idle_percent'].values())
    max_drift=max(max(s['ram_mib'] for s in values)-min(s['ram_mib'] for s in values) for r in rows for values in r['samples'].values())
    pages.append(('3 Footprint and performance interpretation',[
        t(['Metric','x86-64','ARM64'],footprint,[3.5,1.6,1.6]),
        p('No additional Debian runtime packages were installed compared with M3. Stock Weston still brings backend/media/Mesa libraries on disk; M4 does not remove package dependencies to obtain smaller figures. Compiler roots, Rust/C++ toolchains and headers remain outside runtime images. The diagnostic CLI and verification collector are development components included in the measured footprint.'),
        p(f'Every service/app/compositor process sample reports one thread. Service PSS stayed below the 8 MiB gate; the largest measured service PSS increase after 1000 calls was {max_growth} KiB, below 2048 KiB. The largest within-window RAM range was {max_drift:.2f} MiB, below 5 MiB. The lowest measured idle plus I/O-wait CPU fraction was {cpu_min:.2f} percent, above the 95 percent gate.'),
        h('Memory accounting'),
        p('Linux MemAvailable is an estimate of memory available without swapping. PSS apportions shared pages and is a process diagnostic, not whole-system RAM. Kernel memory, cache and PSS overlap and must not be summed. Each window includes its small collector. The 1536 MiB image allocation is a development fixture size, not a minimum installation size.'),
        h('Comparison limits'),
        p('The M3 comparison uses separate cohorts on the same virtual-device profile. Boot-to-boot variation, cache state and the new service affect the result; the delta is not an isolated causal estimate of Rust overhead. Three boots provide observed ranges, not confidence intervals or tail-latency guarantees. First frame is a guest Wayland callback, not physical presentation or firmware-to-desktop latency.'),
    ]))
    pages.append(('4 Individual runs and tests',[
        t(['Target','Run','Initial MiB','Warm MiB','Recovery MiB','IPC p95 ms'],[[LABEL[r['arch']],r['label'][-1],f"{r['memory_mib']['M4']:.2f}",f"{r['memory_mib']['M4_WARM']:.2f}",f"{r['memory_mib']['M4_RECOVERY']:.2f}",f"{r['latency_us']['p95']/1000:.3f}"] for r in rows],[.85,.45,1.2,1.2,1.5,1.2]),
        h('Protocol and authorization'),
        p('Each measured boot passes 18 check categories: version/introspection, write/read, stale revision/epoch, idempotence, wrong type, extra/missing arguments, unknown method/object/interface, unchanged state after rejection, restoration, name-ownership denial, 1000 round trips, unauthorized calls and unique-name bypass denial. Latencies are recorded after the timed loop, so console printing is outside the measured calls.'),
        h('Failure and GUI proof'),
        p('Every boot verifies focus/drawing while a service call is pending, timeout handling, read-back of a late write, SIGKILL/restart with a new epoch, stale-instance rejection, an explicit new write and successful logout. Independent final CLI reads agree with GUI state. The same GUI PID survives; the service PID changes. Scanout checks verify the control background away from the cursor, including its state after recovery.'),
        h('Regression and evidence checks'),
        p('Five Rust state-model tests pass on both Linux targets. Eight Rust host tests, nine M2 analysis tests, 24 M3 analysis tests and 26 M4 evidence tests pass: 72 distinct test cases. C++ builds treat warnings as errors. Rust formatting checks and host-tool Clippy pass. The audit re-derives every record and latency summary, verifies log/pixel hashes, and rejects an altered RAM record and a corrupt screenshot.'),
        h('Issues resolved'),
        p('The first image build encountered a seatd link already created by Debian; link setup is now idempotent. The first ARM64 pilot reached the responsive timeout test but the collector omitted the event timestamp in its matcher; the matcher was corrected, and both pilots were rerun before fresh final builds. Disconnected bus descriptors are excluded from polling. Broker reconnection is not implemented; a bus restart requires a session restart.'),
        p('Rejected/diagnostic attempts remain in evidence/m4-development. A short passing suite does not establish absence of all bugs or long-duration leak freedom.'),
    ]))
    commit=(E/'source-commit.txt').read_text().strip()
    pages.append(('5 Measurement and reproduction',[
        p('The builder is powered off for the sequential cohort. Each architecture first passes an ordinary boot without test injection, then a full excluded warm-up. Three measured boots per target alternate architectures and use pointer, Escape and Tab/Enter logout.'),
        p('Each measured boot waits 60 seconds after frame/state readiness, then emits three RAM/CPU samples five seconds apart. PSS and protocol stress follow that window. After 21 successful GUI writes, a ten-second wait precedes three warm samples. Pause/crash recovery and a final write are followed by another ten-second wait and three recovery samples. PSS scans and fault injection stay outside RAM windows.'),
        p('Both targets use QEMU 11.1.2 TCG, two vCPUs, 1024 MiB, 1024 x 768, virtio GPU/block, USB keyboard/tablet, direct kernel/initramfs and no guest network. Host: Apple M2 Max, 12 logical CPUs, 32 GiB RAM. x86-64 uses q35/CPU max; ARM64 uses virt/cortex-a72. Snapshot disks preserve golden images. Checksum reads warm host caches; other host workloads are uncontrolled and load averages are recorded.'),
        h('Commands'),
        p('In a fresh disposable Linux builder, replace ARCH with arm64 or amd64. Build and audit both, export to build/m4-verified-ARCH, then stop the builder. Include manifests and image-audit sidecars as documented in docs/builder.md.'),
        ('code','sh scripts/build-m4.sh compile ARCH\nsh scripts/build-m4.sh image ARCH /var/tmp/zuno-m4-final-ARCH\nsh scripts/audit-m4-image.sh ARCH /var/tmp/zuno-m4-final-ARCH'),
        p('On the host, with both QEMU targets and a new evidence directory:'),
        ('code','cargo build --release --locked\npython3 scripts/run-native-suite.py evidence/m4-repeat\npython3 scripts/audit_native.py evidence/m4-repeat --self-test'),
        h('Provenance and scope'),
        p(f'Verification source commit: {commit}. The archive contains staged source fingerprints, binary hashes, package inventories, raw traces, native unit-test/build logs, scanouts, JSON, CSV and the executed runner snapshot. Image audits compare production bytes, accounts, policy and branding; post-suite checks verify unchanged golden images. Frozen inputs do not establish bit-for-bit image reproducibility.'),
        p('Physical hardware, acceleration, mobile devices, touch/rotation, text entry/IME, accessibility, multiple windows, durable settings, system-wide reduced-motion effects, broker restart validation, hostile-wire fuzzing, authenticated login and Windows/Mac application compatibility remain unverified. Fault injection requires zuno.m4=verify; ordinary preview boots disable the collector.'),
        ('reference','D-Bus connection API','https://dbus.freedesktop.org/doc/api/html/group__DBusConnection.html'),
        ('reference','D-Bus typed message API','https://dbus.freedesktop.org/doc/api/html/group__DBusMessage.html'),
    ]))
    return pages

def markdown(pages):
    parts=[]
    for i,(title,blocks) in enumerate(pages):
        parts.append(('# ' if i==0 else '## ')+title+'\n')
        for b in blocks:
            if b[0]=='table':
                parts.append('| '+' | '.join(map(str,b[1]))+' |\n| '+' | '.join(['---']*len(b[1]))+' |');parts.extend('| '+' | '.join(map(str,r))+' |' for r in b[2]);parts.append('')
            elif b[0]=='image':parts.append(f'![{b[2]}](../evidence/m4/{b[1].name})\n')
            elif b[0]=='code':parts.append('```sh\n'+b[1]+'\n```\n')
            elif b[0]=='reference':parts.append(f'[{b[1]}]({b[2]})\n')
            else:parts.append(('### ' if b[0]=='h' else '')+b[1]+'\n')
    return '\n'.join(parts)
if __name__=='__main__':
    text=markdown(report());(REPO/'docs/M4-report.md').write_text(text);out=REPO.parent/'ZunoOS_M4_Verified_Results.md';out.write_text(text.replace('../evidence/m4/','zunoos/evidence/m4/'));print(out)
