#!/usr/bin/env python3
"""Require every rebuild gate before publishing a verified replacement index."""
import hashlib,json,re,shutil
from pathlib import Path
repo=Path(__file__).resolve().parents[1];out=repo/'evidence/rebuild-20261114'
assert 'REBUILD_BOTH_IMAGES_COMPLETE' in (out/'assembly.log').read_text()
assert (out/'build.log').read_text().count('M10_FILES_VERIFIED checks=28')==2
assert (out/'build.log').read_text().count('test result: ok. 2 passed')==2
assert (out/'build.log').read_text().count('test result: ok. 5 passed')==2
assert 'REBUILT_BASE_AND_ARM_STATE_AUDITS_COMPLETE' in (out/'image-audits.log').read_text()
assert 'REBUILD_COMPILER_NETWORK_READY' in (out/'network-preflight.log').read_text()
rows={}
for arch in ['amd64','arm64']:
 folder=(repo/f'build/desktop-diag7-rebuilt-20261114-{arch}').resolve()
 assert folder.is_relative_to(Path('/Volumes/Macintosh HD2/ZunoOS/build'))
 gui=json.loads((out/f'{arch}-workflow.json').read_text())
 state=json.loads((out/f'{arch}-state-audit.json').read_text())
 diag=json.loads((out/f'rebuilt-diagnostics-{arch}.json').read_text())
 fat=json.loads((out/f'{arch}-diagnostics-audit.json').read_text())
 assert gui['boots']==2 and state['result']==fat['result']=='verified'
 assert diag['result']=='boot_window_and_failure_collection_passed'
 hashes={line.split(None,1)[1].strip():line.split()[0] for line in (folder/'SHA256SUMS').read_text().splitlines()}
 disk='rootfs.ext4' if arch=='arm64' else 'zunoos-m8-thinkpad-bios.img'
 assert diag['source_sha256']==hashes[disk],'post-QEMU source checksum mismatch'
 assert hashlib.sha256((repo/'scripts/test_rebuilt_desktop.py').read_bytes()).hexdigest()==gui['runner_start_sha256']
 for name,digest in gui['serial_sha256'].items():assert hashlib.sha256((out/name).read_bytes()).hexdigest()==digest
 for name,digest in fat['log_sha256'].items():assert hashlib.sha256((out/f'{arch}-diagnostic-saved-logs'/name).read_bytes()).hexdigest()==digest
 boots=[]
 for boot in [1,2]:
  serial=(out/f'{arch}-boot{boot}.serial.log').read_text()
  name=re.search(r'M8_INVENTORY_SAVED path=/var/log/zuno-hardware/([A-Za-z0-9-]+\.log)',serial).group(1)
  log=out/f'{arch}-saved-bootlogs'/name
  text=log.read_text();samples=[]
  failed=text.split('\nFAILED_UNITS\n',1)[1].split('\nKERNEL_LOG\n',1)[0].strip()
  assert not failed, f'{arch}: failed units: {failed}'
  for sample in re.split(r'M8_IDLE_SAMPLE=\d+ uptime=[^\n]+\n',text)[1:]:
   total=int(re.search(r'^MemTotal:\s+(\d+)',sample,re.M).group(1));avail=int(re.search(r'^MemAvailable:\s+(\d+)',sample,re.M).group(1));samples.append(round((total-avail)/1024,2))
  assert len(samples)==3
  mono=re.search(r'ZUNO_M8 FRAME mono=([\d.]+)',text)
  boots.append({'saved_log':log.name,'guest_first_frame_seconds':float(mono.group(1)) if mono else None,'idle_total_minus_available_mib':samples})
 assert len(boots)==2
 rows[arch]={'folder':str(folder),'primary_file':disk,'sha256':hashes,'logical_primary_bytes':(folder/disk).stat().st_size,'allocated_primary_bytes':(folder/disk).stat().st_blocks*512,'packages':len((folder/'packages.tsv').read_text().splitlines()),'native_binary_bytes':(repo/f'build/m8-{arch}/zuno-settings').stat().st_size,'native_assertions':28,'rust_controls_tests':2,'rust_wifi_tests':5,'qemu_gui_checkpoints':len(gui['checks']),'boots':boots}
result={'status':'verified new source-built replacements','build_id':'diag7-rebuilt-20261114','historical_identity':'Not byte-identical restorations of the deleted diag7 images','scope':'QEMU desktop, persistence, filesystem and offline failure capture only','physical_arm64':'pending','physical_usb':'unchanged','storage':'Macintosh HD2; boot timings are not SSD or physical-hardware benchmarks','architectures':rows}
(out/'verified-results.json').write_text(json.dumps(result,indent=2)+'\n')
for arch,row in rows.items():
 folder=Path(row['folder']);(folder/'REBUILD-VERIFIED.json').write_text(json.dumps(result,indent=2)+'\n')
 shutil.copyfile(out/'provenance.json',folder/'source-provenance.json')
 (folder/'README.txt').write_text('ZunoOS diag7 source rebuild, 14 November 2026\nNew replacement baseline; different identity from the deleted historical diag7.\nPrimary OS file: '+row['primary_file']+'\nARM64 companions: vmlinuz, initrd.img, evidence.vfat (QEMU virt direct boot).\nx86-64 primary disk boots with Legacy BIOS/GRUB.\nREBUILD-SHA256SUMS covers release files; retained QCOW and audit images are separate verification data.\nSee REBUILD-VERIFIED.json and the verification report for exact test scope.\n')
 release=dict(row['sha256'])
 for name in ['README.txt','REBUILD-VERIFIED.json','source-provenance.json','source-inputs.sha256','base-SHA256SUMS','compiler-source-inputs.sha256','initramfs-files.txt','grub-packages.tsv','partition-table.txt','vmlinuz','initrd.img','SHA256SUMS']:
  f=folder/name
  if f.is_file() and name not in release:release[name]=hashlib.sha256(f.read_bytes()).hexdigest()
 (folder/'REBUILD-SHA256SUMS').write_text(''.join(f'{v}  {k}\n' for k,v in sorted(release.items())))
 for name in release: (folder/name).chmod(0o444)
 (folder/'REBUILD-SHA256SUMS').chmod(0o444)
report=repo.parent/'ZunoOS_Rebuilt_Baselines_Verification_2026-11-14.txt'
text='ZunoOS source rebuild verification — 14 November 2026\n\nBoth architectures passed source builds, unit tests, two QEMU desktop boots,\nindependent saved-file/Trash/appearance/permission audits, and automatic\nnetwork-failure capture with independently audited saved FAT evidence.\n\nThese are new replacements built from current C++/Rust project source and\nchecksum-verified M6 Debian roots using the retained M4 compiler environments.\nThey include the current M10 desktop source and M8 recovery/diagnostics. They\ndo not reproduce the deleted historical diag7 hashes. Debian supplies the kernel and system packages; the C++/Rust project\ncomponents were compiled locally.\n\n'
for arch,row in rows.items():
 text+=f"{arch}: {row['folder']}\nPrimary: {row['primary_file']}\nSHA-256: {row['sha256'][row['primary_file']]}\nLogical size: {row['logical_primary_bytes']/2**30:.2f} GiB; allocated: {row['allocated_primary_bytes']/2**30:.2f} GiB\nNative desktop binary: {row['native_binary_bytes']:,} bytes; packages: {row['packages']}\nPassed: 28 C++ assertions, 2 Rust controls tests, 5 Rust Wi-Fi policy tests,\n{row['qemu_gui_checkpoints']} recorded GUI checkpoints across two boots.\n"
 for i,b in enumerate(row['boots'],1):text+=f"Boot {i}: guest first-frame timestamp {b['guest_first_frame_seconds']} seconds; three idle total-minus-available RAM samples {b['idle_total_minus_available_mib']} MiB.\n"
 text+='\n'
text+='ARM64 includes rootfs.ext4, vmlinuz, initrd.img and evidence.vfat for direct QEMU boot. It is not a universal ARM64 USB/phone image. x86-64 has a Legacy BIOS/GRUB disk and retains Wine/7-Zip packages; Windows application workflows were not re-certified in this rebuild.\n\nARM64 desktop runs used HVF; its failure-capture regression also used TCG. x86-64 used TCG. Both used 1 GiB RAM, two vCPUs, 1024x768 display and no NIC. Timings are from images on USB-connected HD2, not a comparison with earlier internal-SSD measurements. RAM figures are kernel MemTotal minus MemAvailable after settling, not total process RSS.\n\nThe first assembly attempt stopped because the compiler VM DNS file was missing. The compiler environment was corrected and assembly restarted; the failed candidate was never accepted. No new OS defect was found within the verified scope.\n\nFinal baselines are read-only. Test writes remain in separate retained QCOW overlays and audit clones. Checksums, packages, base checksums, source inputs and a verification index are beside each image. Full source, build logs, serial logs, screenshots and independent audit results remain in outputs/zunoos/evidence/rebuild-20261114.\n\nPhysical ARM64 testing remains pending. No physical USB was rewritten, and the user-restored earlier desktop preview was preserved.\n'
report.write_text(text)
external=Path('/Volumes/Macintosh HD2/ZunoOS/rebuild-20261114');external.mkdir(exist_ok=True)
shutil.copyfile(report,external/report.name);shutil.copyfile(out/'verified-results.json',external/'verified-results.json')
print(report);print(json.dumps({a:{'packages':r['packages'],'boots':r['boots']} for a,r in rows.items()},indent=2))
