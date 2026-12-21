"""Verify signed roots, screenshot-based startup times and saved-note recovery."""
import configparser
import hashlib
import json
import re
import runpy
import statistics
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image
from apk_note_lifecycle import PACKAGE, HASH


scripts = Path(__file__).resolve().parent
build = (scripts.parent / 'build').resolve()
out = build / 'a4-notepad-cold-r1'
baseline = build / 'a4-app-performance-r1'
signed = build / 'a4-uninstall-ab-r1'


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def verify_release(arch):
    request_path = signed / 'Offline-Signing/signing-request.json'
    assert sha(request_path) == '8d0670505d57baab917840f6bd28193cd8d8902e2544a0668a65a1e9cbb86791'
    enrollment = read(request_path)
    public = build / 'a33-managed-alpha-r1/public/update'
    ssl = '/opt/homebrew/opt/openssl@3/bin/openssl'
    leaf = subprocess.check_output([ssl, 'x509', '-in', public/'leaf.pem', '-outform', 'DER'])
    assert hashlib.sha256(leaf).hexdigest() == enrollment['leaf_der_sha256']['update']
    subprocess.run([ssl, 'verify', '-x509_strict', '-check_ss_sig', '-crl_check',
                    '-trusted', public/'ca.pem', '-CRLfile', public/'crl.pem', public/'leaf.pem'], check=True)
    cms = signed/'public-signatures'/f'{arch}-update.cms'
    manifest = subprocess.check_output([ssl, 'cms', '-verify', '-binary', '-inform', 'DER', '-nointern',
              '-purpose', 'any', '-CAfile', public/'ca.pem', '-certfile', public/'leaf.pem', '-in', cms])
    filename = arch + '-update-manifest.raucm'
    assert hashlib.sha256(manifest).hexdigest() == enrollment['inputs'][filename]
    config = configparser.ConfigParser()
    config.read_string(manifest.decode())
    assert config['update']['version'] == '1.3.10'
    root = config['image.rootfs']['sha256']
    assert root == sha(signed/arch/'root.squashfs')
    return root, sha(cms)


def main():
    history = read(baseline/'verified-results.json')
    recognize = runpy.run_path(str(scripts/'test-a4-app-performance.py'))['recognize']
    trials = []
    original_times = []
    for arch, count in [('amd64', 10), ('arm64', 1)]:
        profile, = [p for p in history['profiles'] if p['architecture'] == arch and p['app'] == 'notepad']
        root, signature = verify_release(arch)
        assert profile['root_sha256'] == root and profile['cms_sha256'] == signature
        oldpath = baseline / profile['boots'][0]['evidence'] / 'receipt.json'
        old = read(oldpath)
        lz4 = build/'android-cold-launch-r8/amd64/cold-r17/android.squashfs'
        if arch=='amd64':
            lz4_digest=sha(lz4)
            assert lz4_digest=='bc2d671778b95de96410bdb89cc7111d09099816731aeec8f6706d3b39fb2866'
        pack_hash = sha(Path(old['runtime_pack']))
        assert pack_hash == profile['runtime_pack_sha256']
        case, = [r for r in read(signed/'verified-results.json')['tests']
                 if (r['architecture'], r['app'], r['choice']) == (arch, 'notepad', 'keep')]
        note = case['note']
        if arch == 'amd64':
            for boot in profile['boots']:
                receipt = baseline / boot['evidence'] / 'receipt.json'
                assert sha(receipt) == boot['receipt_sha256']
                original_times.append(read(receipt)['measurements']['cold']['click_to_visible_s'])
        rows = []
        for receipt in sorted((out/arch).glob('*/*/receipt.json')):
            r = read(receipt)
            path = receipt.parent
            opt = r['qemu_profile']
            assert opt == path.parent.name and r['architecture'] == arch and r['version'] == '1.3.10'
            assert r['slot'] == 'B' and r['root_verified_after_timing'] and r['root_sha256'] == root
            assert r['cms_sha256'] == signature
            if opt=='lz4':
                assert Path(r['runtime_pack'])==lz4 and r['active_pack']['bytes']==lz4.stat().st_size
                assert r['active_pack']['table'][11]==r['active_pack']['signed_pin'][3]
                assert r['active_pack']['signed_pin'][3]=='4f896e2de94f7c36beb7a153942b401e56bf570398f5cd4907ad71799288d6a3'
            else:
                assert r['runtime_pack']==old['runtime_pack']
            if opt == 'prepared':
                prior = baseline/'amd64/notepad/boot-3'
                origin = read(prior/'receipt.json')
                assert origin['parent'] == old['parent'] and origin['root_sha256'] == root
                assert r['art_prepared_before_boot'] and Path(r['parent']).name == 'boot-3.qcow2'
                info = json.loads(subprocess.check_output(['qemu-img','info','--output=json',r['parent']]))
                assert Path(info['full-backing-filename']).resolve() == Path(old['parent']).resolve()
            else:
                assert r['parent'] == old['parent']
            runtime = read(path/'runtime.json')
            assert r['runtime'] == runtime and sha(path/'desktop.serial.log') == runtime['serial_sha256']
            assert (runtime['guest_vcpus'],runtime['guest_memory_mib']) == ((4,4096) if arch=='amd64' else (2,3072))
            if arch == 'amd64':
                flags = set(r['guest_cpu_flags'])
                assert ('la57' in flags) == (opt != 'compact')
            m = r['measurements']['cold']
            assert 0 < m['preceding_negative_s'] < m['click_to_visible_s']
            with Image.open(path/'cold-ready.png') as frame:
                assert recognize(frame.convert('RGB'), True, note)
            result = r['reopened']
            assert result['note_verified_in_reopened_app'] and result['installed_apk_digest_matched']
            assert result['note'] == note and result['package'] == PACKAGE and result['apk_sha256'] == HASH
            assert sha(path/'notepad-reopened.png') == runtime['screenshots']['notepad-reopened']['png_sha256']
            assert not list(path.glob('*-warning.xml'))
            for view in ('reopened-list','reopened-note'):
                nodes = list(ET.parse(path/(view+'.xml')).iter('node'))
                assert any(n.get('package') == PACKAGE and n.get('text') == note for n in nodes)
            assert any(n.get('package') == PACKAGE and
                       (n.get('text') in ('Edit','Save') or n.get('content-desc') in ('Edit','Save')) for n in nodes)
            serial=(path/'desktop.serial.log').read_text(errors='replace')
            def marker(tag):
                match = re.search(r'\[\s*([\d.]+)\][^\n]*?: '+tag+r'\s*$',serial,re.M)
                assert match, tag
                return float(match[1])
            rows.append(dict(arch=arch, profile=opt, evidence=str(path.relative_to(out)),
                             boot_id=r['boot_id'], cold_s=m['click_to_visible_s'], prior_negative_s=m['preceding_negative_s'],
                             icon_to_runtime_guest_s=round(marker('ZUNO_APK_RUNTIME_READY task=launch')-marker('ZUNO_GUIDED APK_ICON'),3),
                             note=note, apk_sha256=HASH, root_sha256=root, cms_sha256=signature, runtime_pack_sha256=(lz4_digest if opt=='lz4' else pack_hash),
                             receipt_sha256=sha(receipt), serial_sha256=runtime['serial_sha256']))
        assert len(rows)==count and sum(r['profile']=='standard' for r in rows)==1
        if arch=='amd64':
            assert all(sum(r['profile']==p for r in rows)==3 for p in ('compact','prepared','lz4'))
        trials.extend(rows)
    assert len({r['boot_id'] for r in trials})==len(trials)
    before=statistics.median(original_times)
    after=statistics.median(r['cold_s'] for r in trials if r['profile']=='compact')
    control,=[r['cold_s'] for r in trials if r['arch']=='amd64' and r['profile']=='standard']
    prepared=statistics.median(r['cold_s'] for r in trials if r['profile']=='prepared')
    fast_times=[r['cold_s'] for r in trials if r['profile']=='lz4']
    fast=statistics.median(fast_times)
    assert fast < min(before,control)
    standard_pack=Path(next(read(out/r['evidence']/'receipt.json')['runtime_pack'] for r in trials if r['arch']=='amd64' and r['profile']=='standard'))
    delta=lz4.stat().st_size-standard_pack.stat().st_size
    cfg=out/'Android-Notepad-x86-64.qemu.conf'
    readback=read(out/'qemu-config-readback.json')
    assert readback==dict(runtime=str(lz4),read_only=True,serial='zuno-droidprofile')
    assert str(lz4) in cfg.read_text() and 'readonly = "on"' in cfg.read_text()
    result=dict(version='1.3.10',slot='B',physical_ARM64='pending',original_times_s=original_times,
                original_median_s=before,fresh_control_s=control,compact_median_s=after,stock_cpu_prepared_art_median_s=prepared,lz4_median_s=fast,extra_media_bytes=delta,lz4_times_s=fast_times,fresh_control_reduction_pct=round(100*(control-fast)/control,2),qemu_config_sha256=sha(cfg),
                saved_s=round(before-fast,3),improvement_percent=round(100*(before-fast)/before,2),runs=trials)
    lines=['ZunoOS 1.3.10 | Android Notepad cold launch in QEMU','',
           f'Original x86-64 median {before:.2f} s across three boots. Fresh standard control {control:.2f} s.',
           f'With the signed-root-pinned LZ4 Android pack, three standard-CPU x86-64 cold boots had a median of {fast:.2f} s.',
           f'Optimized range: {min(fast_times):.2f} to {max(fast_times):.2f} s (all individual timings below).',
           f'The optional pack grows by {delta/1048576:.1f} MiB. Guest vCPUs, guest RAM and the signed root are unchanged.',
           f'Reduction from the original median: {before-fast:.2f} s ({result["improvement_percent"]:.1f}%).',
           f'Reduction from the fresh standard control: {control-fast:.2f} s ({100*(control-fast)/control:.1f}%).','',
           f'The separate compact CPU experiment, starting from the original installation, had a median of {after:.2f} s.',
           f'The ART-prepared stock-pack comparison had a median of {prepared:.2f} s.',
           'Prepared trials use the powered-off disk from baseline boot 3, after ART compilation completed and the original note was retained.','',
           'Architecture   Profile       Click to saved note (s)    Saved note reopened']
    for row in trials:
        lines.append(f'{row["arch"]:14} {row["profile"]:13} {row["cold_s"]:19.3f}    {row["note"]}')
    lines += ['', 'The compact experiment uses QEMU x86 TCG CPU model -cpu max,la57=off,erms=off,fsrm=off.',
              'It selects four-level paging and disables the enhanced/fast-short REP MOVSB hints.',
              'Standard uses -cpu max. Both use four vCPUs, 4096 MiB and the default translation cache.',
              'ARM64 used its existing two-vCPU, 3072 MiB HVF profile. Physical ARM64 is pending.',
              'The standard, LZ4 and compact timings start with fresh VMs using the same powered-off installation per architecture.',
              'Prepared uses a descendant of the x86-64 installation with ART-generated files on disk. No guest memory was restored.',
              'Each trial had a separate disk overlay and an inactive Android runtime at the launcher click.',
              'The timer ends at the first captured frame displaying the original note in the list.',
              'The note was then opened and its text and editor controls checked. The APK and signed root hashes matched.',
              'All runs were sequential. Host filesystem caches could persist. This measures this QEMU host.',
              'The signed OS root matches the earlier benchmark. The LZ4 profile attaches the already authenticated optional pack',
              'on read-only virtio media. Its live dm-verity table and root hash matched the pin inside signed slot B.',
              'The standard, compact and prepared trials used the earlier optional pack. The note check supplied no editor text.',
              'The original image launches a background ART compilation job after the first Android app opens.',
              'On the preparation boot it compiled six packages. The two measured Android directories grew by',
              '133.2 MiB in total (7422 to 143835 KiB). Preparation precedes the timed cold boots.',
              'Only the prepared experiment uses this compilation as a prerequisite. The LZ4 and standard trials use the identical source disk.',
              'The QEMU media configuration is Android-Notepad-x86-64.qemu.conf. Load it with -readconfig in place of the original Android drive and device.',
              'QMP readback verified its raw read-only disk and expected serial. The configuration refers to the existing pack on HD2.',
              'Large overlays are on Seagate. JSON, screenshots, serial traces and UI evidence are on Macintosh HD2.','',
              'From the ZunoOS project root, using an unused trial number:',
              'python3 scripts/test-a4-app-performance.py amd64 notepad N --notepad-cold-profile lz4',
              'Use standard for the x86 control and ARM64 guest.']
    (out/'verified-results.json').write_text(json.dumps(result,indent=2)+'\n')
    (out/'Verification.txt').write_text('\n'.join(lines)+'\n')


if __name__ == '__main__':
    main()
