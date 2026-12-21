from pathlib import Path
import hashlib, json, re

E = Path('evidence/c2-r1')
private_root = Path('/private/tmp')
configs = {'arm64': ('r5', '/private/tmp/zunoos-c2-r5'),
           'amd64': ('r4', '/private/tmp/zunoos-c2-fresh')}
keydata = json.loads(Path('config/c2-credentials.local.json').read_text())
verified = {}

def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda: f.read(8 * 1024 * 1024), b''):
            h.update(b)
    return h.hexdigest()

for arch, (revision, media_root) in configs.items():
    media = json.loads((E / f'{arch}-media-{revision}.json').read_text())
    install = json.loads((E / f'{arch}-independent-{revision}-runtime.json').read_text())
    normal = json.loads((E / f'{arch}-normal-{revision}-runtime.json').read_text())
    cold = json.loads((E / f'{arch}-cold-{revision}-runtime.json').read_text())
    image_audit = json.loads((E / 'image-identity.json').read_text())['architectures'][arch]
    assert normal['result'] == cold['result'] == 'verified'
    assert normal['expected_healthy_slot'] == 'A' and cold['expected_healthy_slot'] == 'B'
    assert image_audit['result'] == 'verified'
    assert image_audit['cases']['normal']['slots']['ordinary-a']['prefix_matches_ordinary_root']
    assert image_audit['cases']['normal']['slots']['ordinary-b']['prefix_matches_ordinary_root']
    assert image_audit['cases']['cold']['slots']['ordinary-a']['unused_tail_entirely_zero']
    assert image_audit['cases']['cold']['slots']['ordinary-b']['unused_tail_entirely_zero']
    assert image_audit['cases']['normal']['GPT'] == image_audit['cases']['cold']['GPT']
    layout = json.loads((E / f'{arch}-corrected-template.json').read_text())
    assert layout['template_sha256'] == image_audit['corrected_template_sha256'] == media['template_sha256']
    assert media['rescue_root_used_MiB'] <= 140
    profile = Path(media_root) / f'c2-r1-{arch}' / f'media-{revision}'
    source_profile = Path(f'/Volumes/Macintosh HD2/ZunoOS/build/c2-r1-{arch}/media-r4')
    assert sha(profile / 'rescue.img') == media['media_sha256'] == sha(source_profile / 'rescue.img')
    assert profile.joinpath('work.img').stat().st_mode & 0o077 == 0
    rescue_log = E / f'{arch}-independent-{revision}.serial.log'
    if arch == 'arm64':
        continuation = json.loads((E / f'{arch}-export-continuation-{revision}.json').read_text())
        assert continuation['result'].startswith('verified continuation') and continuation['clean_shutdown']
        assert continuation['prior_full_independent_matrix_log'] == sha(rescue_log)
    else:
        assert install['result'].startswith('verified independent') and install['clean_shutdown']
    for case, runtime, slot, version in [('normal', normal, 'A', '1.0.0'), ('cold', cold, 'B', '1.1.0')]:
        log = (E / f'{arch}-{case}-{revision}.serial.log').read_text(errors='replace')
        assert f'ZUNO_M9 HEALTHY slot={slot} version={version}' in log
        assert 'reboot: Power down' in log
        assert all(secret not in log for secret in keydata[arch].values())
        for image_name in (f'{arch}-{case}-{revision}-ordinary-note.png',
                           f'{arch}-{case}-{revision}-before-power.png',
                           f'{arch}-{case}-{revision}-power.png'):
            assert (E / image_name).stat().st_size > 1000
    rescue_text = rescue_log.read_text(errors='replace')
    memory = {k: int(v) for k, v in re.findall(
        r'^(MemTotal|MemAvailable|MemFree|Cached):\s+(\d+) kB', rescue_text, re.M)}
    assert set(memory) == {'MemTotal', 'MemAvailable', 'MemFree', 'Cached'}
    verified[arch] = {
      'result': 'verified', 'revision': revision,
      'kernel': '7.3.4-zuno-m12', 'qemu_ram_mib': 1024, 'qemu_vcpus': 2,
      'qemu_acceleration': 'HVF' if arch == 'arm64' else 'TCG',
      'rescue_prompt_memory_sample_kib': memory,
      'media_sha256': media['media_sha256'],
      'template_sha256': media['template_sha256'],
      'fresh_install_and_rescue_checks': install,
      'ordinary_A_desktop': normal,
      'recovered_B_cold_desktop': cold,
      'GPT_and_root_slot_audit': image_audit,
      'credentials_absent_from_accepted_runtime_logs': True,
      'physical_ARM64': 'pending'
    }

result = {
  'milestone': 'C2', 'status': 'verified in QEMU for x86-64 and ARM64',
  'date': '2026-11-23', 'physical_ARM64': 'pending',
  'limits': ['No physical installation tested', 'No physical ARM64 test',
             'No cold-cache or power-loss guarantee', 'No Alpha/Beta admission'],
  'architectures': verified
}
(E / 'verified-results.json').write_text(json.dumps(result, indent=2) + '\n')
print('C2_FINAL_RESULT_VERIFY_PASS')
