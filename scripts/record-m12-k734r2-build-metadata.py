#!/usr/bin/env python3
"""Freeze build provenance only after package and live assembly audits pass."""
from pathlib import Path
import hashlib,json,re,subprocess
E=Path('evidence/m12-k734r2')
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  while b:=f.read(4*1024*1024):h.update(b)
 return h.hexdigest()
def write(n,v):(E/n).write_text(json.dumps(v,indent=2)+'\n')
upstream=json.loads(Path('evidence/m12/kernel-7.3.4-source-verified.json').read_text())
assert upstream['signature_valid']
assert (E/'actual-kernel-inputs.exit').read_text().strip()=='0'
assert (E/'native-installed-bytes.exit').read_text().strip()=='0'
accepted=json.loads(Path('evidence/m11/verified-results.json').read_text())
native_log=(E/'native-installed-bytes.log').read_text()
for a in ['arm64','amd64']:
 for name in ['zuno-settings','zuno-controls']:assert accepted['results'][a]['own_elf'][name]['sha256'] in native_log
for n,v in upstream['files'].items():assert sha(Path('cache/kernel-7.3.4')/n)==v['sha256']
packages={}
for a in ['arm64','amd64']:
 for n in ['finish-m12-k734r2-live','payload-audit']:
  assert (E/f'{a}-{n}.exit').read_text().strip()=='0'
 assert Path(f'evidence/m12/kernel734-{a}-package.exit').read_text().strip()=='0'
 K=Path(f'build/kernel-7.3.4-{a}');S=Path(f'build/m12-k734r2-stage-{a}');D=Path(f'build/m12-k734r2-{a}')
 p=K/f'zuno-kernel-qemu_7.3.4-1_{a}.deb'
 recorded=(K/'package.sha256').read_text().split()[0];assert sha(p)==recorded
 assert sha(K/'vmlinuz')==sha(S/'vmlinuz')
 assert (K/'kernelrelease.txt').read_text().strip()=='7.3.4-zuno-m12'
 cfg=(K/'config').read_text();assert 'CONFIG_RUST=y' not in cfg
 if a=='arm64':assert 'CONFIG_ARM64_4K_PAGES=y' in cfg
 rows=[x.split('\t') for x in (S/'packages-all.tsv').read_text().splitlines()]
 assert any(x[0]=='zuno-kernel-qemu' and x[1]=='7.3.4-1' and x[2]==a and x[-1]=='installed' for x in rows)
 assert not any(x[0].startswith('linux-image-') and x[-1]=='installed' for x in rows)
 assert any(x[0]=='rauc' and x[1]=='1.13-3+deb13u1+zuno1' and x[-1]=='installed' for x in rows)
 packages[a]={'package_sha256':recorded,'package_bytes':p.stat().st_size,'kernel_sha256':sha(K/'vmlinuz'),'kernel_bytes':(K/'vmlinuz').stat().st_size,'config_sha256':sha(K/'config'),'config_diff_sha256':sha(K/'config-diff.txt'),'release':'7.3.4-zuno-m12','debian_old_kernel_removed':True,'kernel_rust_disabled':True,'userland_languages':'C++ and Rust unchanged'}
 baseline=Path('build/m10-ab2-arm64/root-v1.squashfs' if a=='arm64' else 'build/m10-ab4-amd64/root-v1.squashfs')
 size=(D/'root-v1.squashfs').stat().st_size;delta=size-baseline.stat().st_size
 assert delta<=32*1024**2 and (D/'install-template.img').stat().st_size<=3*1024**3
 write(a+'-footprint-qualification.json',{'arch':a,'native_m10_ab_compressed_root_bytes':baseline.stat().st_size,'m12_compressed_root_bytes':size,'compressed_growth_bytes':delta,'template_virtual_bytes':(D/'install-template.img').stat().st_size,'helper_bytes':Path(f'build/m12-bin-{a}/zuno-install').stat().st_size,'kernel_package_replacement':'Debian 6.12 image removed; custom zuno-kernel-qemu 7.3.4-1 installed','kernel_package_bytes':p.stat().st_size,'scope':'Curated QEMU module closure; kernel plus installer changes measured together; no physical driver coverage claim.'})
assert Path('evidence/m12/rauc-status-backport-qualification.exit').read_text().strip()=='0'
rauc_log=Path('evidence/m12/rauc-status-backport-build.log').read_text()
assert rauc_log.count('M12_RAUC_REAL_SOURCE_PARSER_14_CASES_PASS')==2
rauc={a:{'package_sha256':sha(Path(f'build/m12-rauc-{a}/rauc_1.13-3+deb13u1+zuno1_{a}.deb')),'real_source_parser_cases':14} for a in ['arm64','amd64']}
policies={a:json.loads((E/f'{a}-bpf-filesystem-policy.json').read_text()) for a in ['arm64','amd64']}
assert all(not x['configured_restrict_filesystems'] for x in policies.values())
write('kernel-provenance.json',{'optional_bpf_filesystem_filter':policies,'version':'7.3.4','source_signature_valid':True,'upstream':upstream,'both_native_kernel_packages_verified':True,'packages':packages,'rauc_compatibility_backport':rauc,'build_scope':'LLVM 19 inside retained ARM64 compiler SDK; native ARM64 and ARCH=x86 cross compilation; generated module-signing private keys remain inside compiler and are excluded from archives.','experimental_version_not_adopted':'7.4-rc2'})
inputs={}
for folder in ['installer','config/installer','tests/m12','updates/rauc-kernel-status']:
 for p in sorted(Path(folder).rglob('*')):
  if p.is_file() and not p.is_symlink() and 'target' not in p.parts:inputs[str(p)]=sha(p)
for p in sorted(Path('scripts').glob('*')):
 if p.is_file() and ('m12' in p.name or 'k734' in p.name):inputs[str(p)]=sha(p)
reuse=json.loads((E/'reused-native-source-provenance.json').read_text());assert reuse['result']=='matches accepted M11 publication'
inputs.update(reuse['files'])
write('production-inputs.json',inputs)
print('M12_K734_BUILD_METADATA_VERIFIED')
