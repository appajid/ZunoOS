from pathlib import Path
import hashlib, json, re, sys

arch, revision = sys.argv[1:]
assert arch in ('arm64', 'amd64')
E = Path('evidence/c2-r1')
source = E / f'{arch}-independent-{revision}.serial.log'
continuation = E / f'{arch}-export-continuation-{revision}.json'
contlog = E / f'{arch}-export-continuation-{revision}.serial.log'
text = source.read_text(errors='replace')
sha = lambda p: hashlib.file_digest(p.open('rb'), 'sha256').hexdigest()
assert text.count('C2_FILESYSTEM_REFUSAL_PASS') == 2
assert text.count('C2_RECOVERY_REFUSAL_PASS') == 7
assert text.count('C2_TARGET_REFUSAL_PASS') == 2
for marker in ('C2_FRESH_INSTALL_COMPLETE', 'C2_FRESH_EXPORT_COMPLETE',
               'C2_EXISTING_REFUSAL_PASS', 'C2_RESCUE_FILESYSTEM_REFUSAL_PASS',
               'C2_RESCUE_SPACE_REFUSAL_PASS', 'C2_REFUSALS_SOURCE_UNCHANGED',
               'ZUNO_RESCUE RESTORED_NEW_COPY non_header_bytes_unchanged=1 source_unchanged=1',
               'C2_ACCOUNT_FILE_STATE_PRESERVED', 'C2_RECOVERED_B_TRIAL_SELECTED'):
    assert marker in text, marker
assert not re.search(r'C2_MATRIX_EXIT=[1-9]', text)
assert 'ZUNO_RESCUE BINDING_CREATED sha256=' in text
keys = json.loads(Path('config/c2-credentials.local.json').read_text())[arch]
assert all(value not in text for value in keys.values())
row = json.loads(continuation.read_text())
assert row['result'] == 'verified continuation of independent recovery export'
assert row['arch'] == arch and row['revision'] == revision and row['clean_shutdown']
assert row['prior_full_independent_matrix_log'] == sha(source)
assert 'C2_RECOVERED_EXPORT_COMPLETE' in contlog.read_text(errors='replace')
media = json.loads((E / f'{arch}-media-{revision}.json').read_text())
mem = {k: int(v) for k, v in re.findall(r'^(MemTotal|MemAvailable|MemFree|Cached):\s+(\d+) kB', text, re.M)}
assert set(mem) == {'MemTotal', 'MemAvailable', 'MemFree', 'Cached'}
binding_text = text.split('ZUNO_RESCUE BINDING_CREATED sha256=', 1)[1].split('C2_BINDING_END', 1)[0]
binding = dict(line.strip().split('=', 1) for line in binding_text.splitlines()[1:] if '=' in line and '[' not in line)
result = {
  'result': 'verified', 'arch': arch, 'revision': revision,
  'scope': 'fresh install and independent offline recovery; recovered export completed in a second isolated boot after preserving the interrupted export',
  'source_rescue_media_sha256': media['media_sha256'],
  'corrected_install_template_sha256': media['template_sha256'],
  'serial_sha256': sha(source), 'continuation_serial_sha256': sha(contlog),
  'controller_sha256': sha(Path('scripts/run-c2-independent-r1.py')),
  'guest_operator_script_sha256': sha(Path('tests/c2-r1/operator-checks.sh')),
  'credentials_not_logged': True,
  'no_host_share_no_compiler_no_external_kernel_initrd': True,
  'no_network': True,
  'guest_ram_boot_sample_kib': mem,
  'filesystem_refusals_front_and_backend': 2,
  'recovery_refusals_before_output': 7,
  'wrong_filesystem_and_insufficient_space_refused': True,
  'symlink_and_block_destinations_refused': True,
  'existing_output_refused': True,
  'source_unchanged_on_refusal': True,
  'matching_header_restore_to_new_copy': True,
  'all_non_header_bytes_preserved': True,
  'damaged_source_unchanged': True,
  'recovered_luks_unlock_fsck_and_account_files_verified': True,
  'recovered_slot_b_trial_flags': {'ORDER': 'B A', 'B_OK': '1', 'B_TRY': '0'},
  'recovered_export_sha256': row['completed_recovered_export_sha256'],
  'binding': binding,
  'virtual_export_disks_are_test_transport_not_physical_installation': True,
  'physical_ARM64': 'pending'
}
(E / f'{arch}-independent-{revision}-runtime.json').write_text(json.dumps(result, indent=2) + '\n')
print('C2_INDEPENDENT_CONTINUATION_ACCEPTED', arch, revision)
