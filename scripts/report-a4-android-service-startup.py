"""Verify signed-slot cold-launch evidence for the Android service settings trial."""
import argparse
import json
from pathlib import Path
import runpy
import shutil
import xml.etree.ElementTree as ET
from statistics import median

audit = runpy.run_path(str(Path(__file__).with_name('report-a4-notepad-cold-comparison.py')))
read, sha, build = audit['read'], audit['sha'], audit['build']
baseline = build/'a4-notepad-cold-r3'
out = build/'a4-notepad-cold-r5'


def report(selected):
    historical = read(baseline/'verified-results.json')
    control = historical['candidate']
    target = historical['candidate_median_s']
    assert round(target, 2) == 82.68 and historical['target_met']
    policies = audit['bench']['SERVICE_PROFILES']
    if selected not in policies:
        raise ValueError('Unrecognized service profile')
    rows = []
    for arch in ('amd64','arm64'):
        root, cms = audit['audit']['verify_release'](arch)
        reference = next(r for r in historical['runs'] if r['architecture']==arch and
                         r['profile']==(control if arch=='amd64' else 'standard'))
        receipt = baseline/reference['folder']/'receipt.json'
        assert sha(receipt)==reference['receipt_sha256']
        previous = read(receipt)
        pack_hash = sha(Path(previous['runtime_pack']))
        assert pack_hash == reference['pack_sha256']
        for receipt in sorted((out/arch).glob('*/*/receipt.json')):
            row = audit['verify_run'](receipt,root,cms,previous,reference['note'],pack_hash,out)
            run = read(receipt)
            nodes=ET.parse(receipt.parent/'reopened-note.xml').iter('node')
            controls={n.get('content-desc') for n in nodes if n.get('package')==audit['PACKAGE']}
            row['window_controls']={'Minimize','Maximize','Close'} <= controls
            if 'profile_helper_sha256' in run:
                row['profile_helper_sha256']=run['profile_helper_sha256']
                row['default_restore_checked']=run.get('profile_default_restore_checked',False)
            property_profile='lz4-compact-cache-art-io' if row['profile']=='lz4-compact-cache-art-reboot-io' else row['profile']
            if property_profile in policies:
                props = run['android_service_properties']
                assert all(props[k]==v for k,v in policies[property_profile].items())
                assert props['ro.zygote']=='zygote64_32'
                row['live_android_properties'] = props
            rows.append(row)
    def group(name):
        return [r for r in rows if r['profile']==name]
    def times(rows):
        return [r['seconds'] for r in rows]
    regular, candidate, arm = group(control), group(selected), group('standard')
    confirmation=None
    if selected=='lz4-compact-cache-art-io':
        confirmation,=[r for r in candidate if Path(r['folder']).name=='boot-4']
        candidate=[r for r in candidate if r!=confirmation]
    assert len(regular)==len(candidate)==3 and len(arm)==1 and arm[0]['architecture']=='arm64'
    assert len(set(r['boot'] for r in rows))==len(rows)
    def service(rows):
        return median(r['guest_stages_s']['container_to_app_services'] for r in rows)
    current, original = median(times(candidate)), median(times(regular))
    assert all(r['window_controls'] for r in regular+arm)
    windowed=all(r['window_controls'] for r in candidate)
    pooled=median(times(candidate)+([confirmation['seconds']] if confirmation else []))
    accepted = current < target and current < original and service(candidate) < service(regular) and windowed
    result = dict(signed_version='1.3.10',slot='B',selected=selected,target_met=accepted,
                  historical_x86_median_s=target,control_x86_median_s=original,
                  candidate_x86_median_s=current,including_confirmation_median_s=pooled,including_confirmation_below_target=pooled<target,confirmation_s=confirmation['seconds'] if confirmation else None,candidate_below_target=sum(v<target for v in times(candidate)),
                  control_guest_service_median_s=service(regular),candidate_guest_service_median_s=service(candidate),
                  android_properties=policies[selected],windowed_tablet_verified=windowed,
                  runs=rows,delta_vs_historical_s=round(target-current,3),
                  delta_vs_fresh_control_s=round(original-current,3),physical_ARM64='pending')
    lines=['ZunoOS signed 1.3.10, slot B — Android service startup','',
           'The candidate met both cold-launch thresholds and reduced the guest service interval.' if accepted else
           'The candidate failed at least one qualification threshold. Retain the existing launcher.',
           '',f'x86-64 at four vCPUs and 4096 MiB guest RAM. Qualified benchmark {target:.3f} s.',
           f'Fresh controls {times(regular)} s, median {original:.3f} s.',
           f'Candidate {times(candidate)} s, median {current:.3f} s.',
           f'Container start to Android app services ready, from the guest serial clock: {service(regular):.3f} s control, {service(candidate):.3f} s candidate.',
           'Host click-to-visible timing includes launcher input and ends on the first screenshot showing the original saved note.',
           'Every run starts a fresh QEMU process from a powered-off encrypted installation. The Android service, system_server and app are stopped before the click. Host disk caches can persist.',
           'The service settings are local to the Android installation on the writable test overlay. Signed root and authenticated runtime-pack hashes match the baseline.',
           'The release CMS, certificate and revocation list, runtime digests, APK identity, captured note and two-pane editor UI were checked.',
           f'ARM64 QEMU used its usual 2 vCPUs and 3072 MiB RAM. The original note reopened in {arm[0]["seconds"]:.3f} s.',
           'Physical ARM64 testing is pending.','', 'Individual verified runs']
    if confirmation:
        assert confirmation['window_controls']
        lines[lines.index('Individual verified runs'):lines.index('Individual verified runs')]=[
            f'Independent fourth boot from the original disk: {confirmation["seconds"]:.3f} s. The median across all four comparable cold boots was {pooled:.3f} s.',
            'The three-boot comparison and fourth observation are reported separately. The four-boot median also met the historical target.' if pooled<target else 'The three-boot comparison met the timing target but the median including the independent fourth boot exceeded it.','']
    if selected=='lz4-compact-cache-art-io' and accepted:
        persistence,=group('lz4-compact-cache-art-reboot-io')
        assert persistence['window_controls'] and not persistence.get('profile_helper_sha256')
        result['persisted_after_guest_reboot']=True
        result['release_default']='retain qualified r3 launcher; ART profile optional'
        helper=Path(__file__).with_name('set-android-qemu-art-profile.sh')
        helper_hash=sha(helper)
        assert any(r.get('profile_helper_sha256')==helper_hash and r['default_restore_checked'] for r in candidate)
        shutil.copy2(helper,out/helper.name)
        assert sha(out/helper.name)==helper_hash
        result['optional_guest_helper']={'file':helper.name,'sha256':helper_hash}
        lines[2:2]=[f'The original three-boot median was {current:.3f} s, and the all-four median was {pooled:.3f} s. Keep the existing release default. The ART configuration is available as an optional QEMU profile.',
                     f'A separate cold boot of the powered-off configured disk recovered the saved note in {persistence["seconds"]:.3f} s, with desktop controls and both runtime settings present without reapplying the profile. This boot has a different parent and is excluded from the timing comparison.',
                     'The optional x86-64 profile sets the Android runtime starting heap to 16 MiB and the JIT compilation threshold to 30000. The guest VM still has 4096 MiB. Both settings were measured together.',
                     'On an initialized x86-64 1.3.10 QEMU guest, while the Android service is inactive, run set-android-qemu-art-profile.sh enable as root. Use default to restore the platform settings. The signed system and the read-only Android pack use their existing bytes.',
                     'Android Runtime reads these options during VM creation. Source: https://github.com/LineageOS/android_frameworks_base/blob/lineage-20.0/core/jni/AndroidRuntime.cpp',
                     'The profile preserved the separate note list, editor and desktop window controls. Repeat-launch speed and other APKs have not been qualified for these settings.','']
    excluded={'lowgfx-1.log':'Android did not report the graphics setting.',
              'lowram-1.log':'Android did not report the low-memory setting.',
              'lowgfx-2.log':'The configuration tool required Python in the minimal guest. It was replaced with shell and awk.'}
    result['excluded_setup_trials']=[]
    for log,reason in excluded.items():
        path=out/log
        assert path.is_file() and 'Traceback' in path.read_text() and 'A4_APP_PERFORMANCE_PASS' not in path.read_text()
        result['excluded_setup_trials'].append(dict(log=log,sha256=sha(path),reason=reason))
    lines[lines.index('Individual verified runs'):lines.index('Individual verified runs')]=[
        'Three setup trials produced no completed receipts and were excluded. See the exclusions and log digests in verified-results.json.',
        'The low-memory Android mode opened the two-pane editor without the desktop window controls.' if group('lz4-compact-cache-lowram-io') and not all(r['window_controls'] for r in group('lz4-compact-cache-lowram-io')) else '',
        'Read-only host signature verification and screenshot checks are reproducible using scripts/report-a4-android-service-startup.py plus the selected profile name.','']
    lines.extend(f'{r["folder"]}  {r["seconds"]:.3f} s  {r["note"]}' for r in rows)
    (out/'verified-results.json').write_text(json.dumps(result,indent=2)+'\n')
    (out/'Verification.txt').write_text('\n'.join(lines)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('profile')
    report(parser.parse_args().profile)
