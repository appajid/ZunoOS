#!/usr/bin/env python3
"""Require raw GUI, storage and filesystem-test evidence before reporting M10.8."""
import json,re,hashlib,statistics
from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path
repo=Path(__file__).resolve().parents[1];ev=repo/'evidence/m10.8'
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
assert 'M108_BOTH_RELEASE_IMAGES_PATCHED' in (ev/'patch.log').read_text()
assert 'M108_SDK_SOURCE_MATCH' in (ev/'compiler-source-verification.log').read_text()
for name,digest in json.loads((ev/'source-inputs.json').read_text()).items():assert sha(repo/name)==digest,name
assert 'M108_BOTH_DEADLINES_PASS' in (ev/'deadline-tests.log').read_text()
for name,digest in json.loads((ev/'visual-review.json').read_text())['reviewed'].items():assert sha(ev/name)==digest
assert 'M108_TARGET_KERNEL_4K_VERIFIED' in (ev/'target-page-size.log').read_text()
elf=json.loads((ev/'elf-layout-verified.json').read_text())
results={}
for arch in ['arm64','amd64']:
 export=json.loads((ev/f'{arch}-audit-export.json').read_text());assert export['comparison']=='Images are identical.' and export['arch']==arch
 assert 'M105_DEADLINE_VERIFIED' in (ev/f'{arch}-deadline.log').read_text()
 r=json.loads((ev/f'{arch}-workflow.json').read_text());audit=json.loads((ev/f'{arch}-state-audit.json').read_text());assert audit['result']=='verified' and r['boots']==3
 for name,digest in r['serial_sha256'].items():assert sha(ev/name)==digest
 for boot in [1,2,3]:
  boot_text=(ev/f'{arch}-boot{boot}.serial.log').read_text();assert 'ZUNO_M108 PAGE_SIZE bytes=4096' in boot_text; assert 'M104_WAYLAND_SOCKET_READY' in boot_text and 'M104_TEST_ONLY_WESTON_DELAY_BEGIN' not in boot_text
 text=(ev/f'{arch}-boot1.serial.log').read_text();after=text.split('FILE_ACTION kind=5 ok=0',1)[1];assert re.search(r'FILE_SELECTION index=(\d+)',after)[1]=='90','rejected save reset selection'
 assert (ev/'build.log').read_text().count('M10_FILES_VERIFIED checks=28')==2
 assert (ev/'build.log').read_text().count('M102_SEARCH_VERIFIED checks=28')==2
 assert (ev/'build.log').read_text().count('M103_APPEARANCE_VERIFIED checks=37')==2
 assert (ev/'build.log').read_text().count('M104_RECENT_VERIFIED checks=55')==2
 assert 'M108_BOTH_BUILDS_PASS' in (ev/'build.log').read_text()
 assert (ev/'build.log').read_text().count('M105_QUICK_VERIFIED checks=44')==2
 assert (ev/'build.log').read_text().count('M106_KEYBOARD_VERIFIED checks=62')==2
 assert (ev/'build.log').read_text().count('M107_PANELS_VERIFIED checks=54')==2
 assert (ev/'build.log').read_text().count('M108_TRASH_VERIFIED checks=42')==2
 assert hashlib.sha256((repo/'scripts/test_m108.py').read_bytes()).hexdigest()==r['runner_start_sha256']
 assert 'SEARCH bytes=9 matches=1' in text and 'SEARCH bytes=12 matches=0' in text
 assert 'PREFERENCE kind=color light=1 wallpaper=1 ok=1' in text
 assert 'APPEARANCE_OPEN light=0 wallpaper=1' in text
 assert 'ZUNO_M103 LOADED light=1 wallpaper=1' in (ev/f'{arch}-boot2.serial.log').read_text()
 assert 'RECENT_VIEW count=3' in text and 'RECENT_OPEN ok=1 count=3 depth=0' in text
 assert 'RECENT_CLEAR ok=1 count=0' in (ev/f'{arch}-boot2.serial.log').read_text()
 assert 'RECENT_VIEW count=0' in (ev/f'{arch}-boot3.serial.log').read_text()
 assert 'SEARCH bytes=7 matches=1' in (ev/f'{arch}-boot2.serial.log').read_text()
 for boot in [1,2,3]:
  text5=(ev/f'{arch}-boot{boot}.serial.log').read_text()
  assert 'QUICK_OPEN' in text5 and text5.count('SNAPSHOT valid=1 status_request=1')>=3
  assert 'SNAPSHOT valid=0 status_request=0' in text5
  assert 'CONTROL_REPLY ok=0' in text5,'expected explicit unavailable-audio feedback in no-audio fixture'
  for action in [1,3,5,6,8,9]:assert f'ACTION id={action}' in text5
  assert text5.count('ACTION id=9')==4 # Two shortcut toggles plus two newly focused activations.
 for boot in [1,2,3]:
  text6=(ev/f'{arch}-boot{boot}.serial.log').read_text()
  for marker in ['FOCUS page=0 item=8','GUIDE page=10 sheet=0','GUIDE_SHEET sheet=1','ACTIVATE page=0 item=0','ACTIVATE page=7 item=1','ACTIVATE page=9 item=9','ACTIVATE page=5 item=2','ACTIVATE page=5 item=4']:
   assert marker in text6,marker
 for boot in [1,2,3]:
  text7=(ev/f'{arch}-boot{boot}.serial.log').read_text()
  for marker in ['FOCUS page=2 item=0 field=2','NETWORK action=0 accepted=1','NETWORK action=2','GUIDE_SHEET sheet=2','AUDIO_TARGET value=0','AUDIO_TARGET value=100','AUDIO_TARGET value=90','AUDIO action=0 target=90','AUDIO action=1 target=90','AUDIO action=2 target=90']:
   assert marker in text7,marker
  assert f'boot{boot}: Connect focus visible before request' in r['checks']
  assert 'testpass42' not in text7 and '74657374706173733432' not in text7,'test password leaked to diagnostics'
 b1=(ev/f'{arch}-boot1.serial.log').read_text();b2=(ev/f'{arch}-boot2.serial.log').read_text();b3=(ev/f'{arch}-boot3.serial.log').read_text()
 assert 'TRASH_OPEN count=1' in b1 and 'TRASH_PREVIEW ok=1' in b1
 assert 'TRASH_OPEN count=1' in b2 and 'TRASH_RESTORE moved=0 durable=0 count=1' in b2
 assert b2.count('TRASH_RESTORE moved=1 durable=1 count=0')==1 and 'TRASH_PREVIEW ok=0' in b2
 assert 'TRASH_OPEN count=0' in b3 and 'SEARCH bytes=14 matches=1' in b3 and 'RECENT_CLEAR ok=1 count=0' in b3
 assert audit['cross_boot_trash_recovery'] and audit['trash_collision_preserved_existing_note'] and audit['recovered_file_bytes']==19
 samples=[];cpu=[];pss=[]
 for p in sorted((ev/f'{arch}-saved-bootlogs').glob('*.log')):
  log=p.read_text();assert not log.split('\nFAILED_UNITS\n',1)[1].split('\nKERNEL_LOG\n',1)[0].strip();parts=log.split('M8_IDLE_SAMPLE=')[1:];assert len(parts)==3;stats=[]
  for part in parts:
   values={k:int(v) for k,v in re.findall(r'\b(MemTotal|MemAvailable):\s+(\d+)',part)};samples.append((values['MemTotal']-values['MemAvailable'])/1024)
   fields=re.search(r'^cpu\s+([\d ]+)$',part,re.M)[1].split();stats.append([int(x) for x in fields[:8]])
  for a,b in zip(stats,stats[1:]):
   ds=[y-x for x,y in zip(a,b)];cpu.append(100*(sum(ds)-ds[3]-ds[4])/sum(ds))
  for section in log.split('M8_PROCESS ')[1:]:
   m=re.search(r'^Pss:\s+(\d+) kB',section,re.M)
   if m:pss.append({'name':section.split()[0],'mib':int(m[1])/1024})
 assert len(samples)==9
 frames=[]
 for boot in [1,2,3]:frames.append(float(re.search(r'ZUNO_M8 FRAME mono=([\d.]+)',(ev/f'{arch}-boot{boot}.serial.log').read_text())[1]))
 assert elf[arch]['result']=='verified' and elf[arch]['kernel_profile_page_bytes']==4096
 binary=repo/f'build/m10.8-{arch}/zuno-settings';assert sha(binary)==audit['native_image_binary_sha256']
 assert sha(binary)==elf[arch]['sha256']
 base=repo/f'build/m10.7-{arch}/zuno-settings'
 reference=json.loads((repo/'evidence/m10.7/verified-results.json').read_text())['results'][arch]
 assert sha(base)==reference['native_sha256'],'M10.7 native baseline changed'
 prior_samples=reference['idle_ram_mib_samples']
 assert binary.stat().st_size-base.stat().st_size<=24576,'native size growth exceeded 24 KiB'
 ram_delta=statistics.median(samples)-statistics.median(prior_samples)
 assert ram_delta<=32,'idle RAM median growth exceeded 32 MiB'
 assert max(cpu)<=3,'idle guest CPU exceeded 3 percent'
 scan_us=[int(x) for x in re.findall(r'ZUNO_M102 SEARCH [^\n]*scan_us=(\d+)',text)]
 assert scan_us
 # Keyboard event delivery includes deliberate QMP pacing; scan_us measures only bounded native list/filter work.
 assert max(scan_us)<=500000,'a 90-entry native search scan exceeded 500 ms'
 results[arch]={'elf_layout':elf[arch],'trash_recovery_checks':42,'network_audio_checks':54,'keyboard_guide_checks':62,'quick_checks':44,'streaming_deadline_checks':1,'streaming_deadline_elapsed_s':float(re.search(r'elapsed_s=([0-9.]+)',(ev/f'{arch}-deadline.log').read_text())[1]),'streaming_deadline_log_sha256':sha(ev/f'{arch}-deadline.log'),'search_scan_us':scan_us,'search_scan_max_us':max(scan_us),'idle_ram_delta_median_mib':round(ram_delta,2),'native_growth_bytes':binary.stat().st_size-base.stat().st_size,'gui_checks':len(r['checks']),'boots':3,'filesystem_checks':28,'search_navigation_checks':28,'appearance_checks':37,'recent_checks':55,'native_bytes':binary.stat().st_size,'prior_m107_native_bytes':base.stat().st_size,'native_sha256':sha(binary),'idle_ram_mib_samples':[round(x,2) for x in samples],'idle_ram_median_mib':round(statistics.median(samples),2),'idle_cpu_busy_percent':[round(x,2) for x in cpu],'first_frame_monotonic_s':frames,'selected_process_pss':pss,'persistence_audit':audit,'serial_sha256':r['serial_sha256']}
report={'status':'M10.8 verified in QEMU; M10 remains open','date':datetime.now(ZoneInfo('Asia/Kolkata')).date().isoformat(),'physical_arm64':'pending','usb':'unchanged','profiles':'mutable M8-derived desktop fixtures; not integrated with signed M9 slots','results':results,'reference':'https://flowos.veloticstudios.com/','limitations':['ARM64 binaries use 4 KiB ELF alignment for the verified 4 KiB kernel profile; 16/64 KiB kernels require separate builds and verification','Trash browser capped at 128 entries / 4096 scanned; read-only previews 8 KiB','no permanent deletion/empty-bin operation or automatic trash index','ASCII recovery names <=80 bytes; opaque/unsupported names need an explicit safe proposal','Network is WPA2 request entry, not scanning or verified connectivity','password draft retained before accepted transport send; field clear is not secure memory erasure','Audio level is requested and applied explicitly with keyboard; pointer slider retains immediate apply','keyboard focus covers Home, Quick Settings, Appearance, Power, Network and Audio; not every application','guide captures launcher actions, not compositor shortcuts; it is not a lock','explicit snapshots only; no live monitoring or hardware discovery','card 0 Master control; QEMU cannot certify physical sound or Wi-Fi','retained M10.4 startup helper; inherited shared-runtime XDG mode warning remains','immediate Undo is session-only; Trash browser restores flat entries to Personal root, not original nested paths','activity feedback only, no external notification protocol','no authenticated screen lock','no full IME or accessibility interface certification','1024x768 QEMU workflow, additional scaling remains open','recently opened regular-file previews only; eight relative paths, max 2048 bytes each','recent preview is read-only and preserves the Files draft and location','pathname history, not inode tracking or recursive indexing','clear history is logical removal, not secure erasure','desktop-only color palettes; applications retain their own presentation','clean-reboot persistence; arbitrary power-loss not certified','8 KiB text-preview/new-file workflow; no overwrite editor','current-folder filename filter only; ASCII case folding and exact other UTF-8 bytes','64-byte query and 32-folder capability-depth caps; no recursive search or indexer','512-entry list / 4096 directory-entry scan caps']}
report['budgets']={'native_growth_max_bytes':24576,'idle_ram_median_delta_max_mib':32,'idle_cpu_max_percent':3,'native_90_entry_search_max_us':500000}
(ev/'verified-results.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
