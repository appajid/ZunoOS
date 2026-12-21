#!/usr/bin/env python3
"""Evidence gate, not a replacement for firmware/GUI/disk verification."""
from pathlib import Path
import json,hashlib,re,datetime
E=Path('evidence/m12-k734r2');refs={}
def load(n):
 p=E/n;b=p.read_bytes();refs[n]=hashlib.sha256(b).hexdigest();return json.loads(b)
def zero(n):
 p=E/n;assert p.read_text().strip()=='0',n;refs[n]=hashlib.sha256(p.read_bytes()).hexdigest()
q=load('qemu-queue-status.json');assert q['active'] is None and len(q['completed'])==16 and all(x['exit']==0 for x in q['completed'])
results={}
for a in ['arm64','amd64']:
 install=load(a+'-installation.json');assert install['two_installs'] and install['seven_guard_cases']
 for n in ['installed','identity-repeat','user','wrong','recovery','update','badboot','unlock-interrupted','signature-rejected']:
  zero(f'{a}-{n}-state-audit.exit');assert load(f'{a}-{n}-state-audit.json')['result']=='verified'
 for n in ['user','wrong','recovery','update','badboot','unlock-interrupted','signature-rejected']:
  assert load(f'{a}-{n}.json')['result']=='verified';assert load(f'{a}-{n}-slots-audit.json')['result']=='verified'
 original=load(a+'-installed-state-audit.json');repeat=load(a+'-identity-repeat-state-audit.json');assert original['machine_id']!=repeat['machine_id']
 normal=load(a+'-user-state-audit.json')['user_tree'];assert normal==original['user_tree'],'user metadata changed on first boot'
 for n in ['user','wrong','recovery','update','badboot','unlock-interrupted','signature-rejected','header-recovery']:
  current=load(f'{a}-{n}-state-audit.json');assert current['machine_id']==original['machine_id'] and current['shadow_sha256']==original['shadow_sha256']
  if n in ['update','badboot','signature-rejected']:assert current['user_tree']==load(f'{a}-{n}-user-before.json')
  elif n in ['wrong','header-recovery']:assert current['user_tree']==original['user_tree']
  else:assert current['user_tree']==normal
 assert 'signature verification failed:' in (E/f'{a}-signature-rejected.serial.log').read_text(errors='replace').lower()
 zero(a+'-header-recovery.exit');assert load(a+'-unlock-interrupted-summary.json')['result']=='verified'
 zero(a+'-payload-audit.exit')
 footprint=load(a+'-footprint-qualification.json');assert footprint['compressed_growth_bytes']<=32*1024**2 and footprint['template_virtual_bytes']<=3*1024**3
 gpts=[load(f'{a}-{n}-gpt-audit.json') for n in ['installed','identity-repeat']];assert gpts[0]['disk_guid']!=gpts[1]['disk_guid'];assert not ({x['guid'] for x in gpts[0]['partitions']}&{x['guid'] for x in gpts[1]['partitions']})
 identities=load(a+'-identity-qualification.json');assert identities['all_persistent_filesystem_ids_distinct']
 metadata=load(a+'-installed-luks-metadata.json');assert set(metadata['keyslots'])=={'0','1'}
 for k in metadata['keyslots'].values():assert k['kdf']['type']=='argon2id' and k['kdf']['memory']<=65536 and k['kdf']['cpus']<=2
 crypto=metadata['segments']['0'];assert crypto['type']=='crypt' and crypto['encryption']=='aes-xts-plain64'
 boot=load(a+'-boot-observation.json');assert boot['kernel']=='7.3.4-zuno-m12' and boot['unlock_prompt_count']==1
 resources=load(a+'-resource-results.json');assert resources['delta_mib']<=32 and max(resources['quiet_idle_cpu_percent'])<=3
 elf=load(a+'-elf-and-payload-audit.json');assert elf['helper_bytes']<=524288 and elf['desktop_matches_m11'] and elf['no_installer_in_installed_root'] and elf['no_wine_or_translation_in_installed_root']
 results[a]={'resources':resources,'boot_observation':boot,'machine_id':original['machine_id'],'helper_bytes':elf['helper_bytes'],'all_installer_guards':7,'fresh_installs':2,'real_boot_cases':['user','wrong','recovery','update','badboot','unlock-interrupted','signature-rejected'],'header_recovery':'verified','user_tree_preserved':'verified','physical_installation':'not verified'}
visual=load('normal-desktop-visual-review.json')
for a in ['arm64','amd64']:assert hashlib.sha256((E/f'{a}-user.png').read_bytes()).hexdigest()==visual[a]['png_sha256']
kernel=load('kernel-provenance.json');assert kernel['source_signature_valid'] and kernel['both_native_kernel_packages_verified']
assert load('reused-native-source-provenance.json')['result']=='matches accepted M11 publication'
source=load('production-inputs.json')
for n,h in source.items():assert hashlib.sha256(Path(n).read_bytes()).hexdigest()==h,n
zero('postprocess.exit');zero('bpf-filesystem-policy.exit');zero('native-installed-bytes.exit');zero('installer-native-provenance.exit');zero('signature-audits.exit');zero('signature-rejection-queue.exit');zero('artifact-reference-qualification.exit');zero('artifact-readback.exit');zero('compiler-container-check.exit');assert load('compiler-shutdown.json')['root_remounted_read_only'];assert load('compiler-loop-final-restored.json')['result']=='unchanged defaults verified'
assert load('secret-log-scan.json')['result']=='no literal fixture credentials in runtime logs'
r={'status':'M12 Linux 7.3.4 QEMU installer/encrypted-state qualification verified','kernel':'7.3.4-zuno-m12','results':results,'physical_arm64':'pending','physical_m12_thinkpad':'pending','usb':'unchanged','production_ready':False,'limits':['single virtio disk QEMU contract','regular-file installer only','unencrypted system/bootloader; no verified boot','no dual boot/in-place migration','native-only profile; optional Wine omitted','synthetic test credentials and development update trust'],'evidence_sha256':refs}
(E/'verified-results.json').write_text(json.dumps(r,indent=2)+'\n');print('M12_QEMU_ACCEPTANCE_GATES_PASS')
