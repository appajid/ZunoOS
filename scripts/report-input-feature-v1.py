from pathlib import Path
import json,hashlib,datetime
from zoneinfo import ZoneInfo
E=Path('evidence/m15.1-input-v1');sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();proofs={};rows={}
for p,h in json.loads((E/'runtime-inputs.json').read_text()).items():assert sha(p)==h,p
compiled=json.loads((E/'compiled-source-provenance.json').read_text());assert compiled['result']=='verified'
for p,h in json.loads((E/'keyboard-followup-input.json').read_text()).items():assert sha(p)==h,p
for a in ['arm64','amd64']:
 assert (E/f'{a}-native-r4.exit').read_text().strip()=='0'
 assert 'INPUT_LAYOUT_SHAPING_US_LOCK_PASS' in (E/f'{a}-layout-tests-r4.log').read_text()
 head=json.loads((E/f'{a}-r3-headless-protocol.json').read_text());assert head['result']=='verified'
 for boot in [1,2]:
  p=E/f'{a}-boot{boot}.json';r=json.loads(p.read_text());assert r['result']=='verified';s=(E/f'{a}-boot{boot}.serial.log').read_bytes();assert hashlib.sha256(s).hexdigest()==r['serial_sha256'];text=s.decode(errors='replace')
  for bad in ['Kernel panic','Segmentation fault','segfault at','Out of memory: Killed process','BUG: finalizing a layer','status=11/SEGV','M12_AGENT_READY','M147_DIAGNOSTIC_TOOLS','M12LoginPassword42','M12UserUnlockPassword']:assert bad not in text,(a,bad)
  for marker in ['ZUNO_INPUT_READY','ZUNO_INPUT_STOPPED','AUTH_DENIED','AUTH_SUCCESS','reboot: Power down']:assert marker in text,(a,boot,marker)
  if boot==1:
   for i in range(6):assert f'ZUNO_INPUT_SELECTED id={i} saved=1' in text
  else:assert 'ZUNO_INPUT_READY selected=5 layouts=6' in text
  proofs[str(p)]=sha(p)
 p=E/f'{a}-boot3.json';follow=json.loads(p.read_text());assert follow['result']=='verified' and follow['six_layouts_keyboard_selected'];serial=E/f'{a}-boot3.serial.log';assert sha(serial)==follow['serial_sha256'];t=serial.read_text(errors='replace')
 for i in range(6):assert f'ZUNO_INPUT_SELECTED id={i} saved=1' in t
 assert 'ZUNO_INPUT_STOPPED' in t and 'reboot: Power down' in t
 proofs[str(p)]=sha(p)
 for label in ['root-audit','private-state-audit']:
  p=E/f'{a}-{label}.json';r=json.loads(p.read_text());assert r['result']=='verified';proofs[str(p)]=sha(p)
 rows[a]={'product':json.loads((E/f'{a}-native-products.json').read_text()),'root':json.loads((E/f'{a}-root-audit.json').read_text()),'state':json.loads((E/f'{a}-private-state-audit.json').read_text()),'real_headless_protocol':head,'ordinary_QEMU_cold_boots':3}
assert json.loads((E/'visual-review.json').read_text())['result']=='verified'
fonts=json.loads(Path('assets/fonts/indic-v1/manifest.json').read_text());font_bytes=sum(r['bytes'] for r in fonts['files'].values())
result={'status':'input/status desktop feature verified','date':datetime.datetime.now(ZoneInfo('Asia/Kolkata')).isoformat(),'scope':'next desktop input/status feature; not full M15.1 or Alpha/Beta acceptance','layouts':['English (US)','Hindi InScript','Telugu InScript','Tamil InScript','Kannada InScript','Malayalam InScript'],'default':'English (US)','fonts_with_license_bytes':font_bytes,'no_new_idle_daemon':True,'existing_Pango_HarfBuzz_XKB_runtime_reused':True,'newly_mapped_libraries':'Pango is now used by native text rendering; existing on-disk presence does not imply zero additional RSS','memory_performance_scope':'binary/root/font size gates verified; whole-system RAM/CPU and boot-time benchmarking not performed in this feature run','results':rows,'proofs':proofs,'Bluetooth':'icon and honest unconfigured page only; discovery/pairing not implemented','custom_Telugu_keyboard':'awaiting future source; standard Telugu InScript is available','physical_ARM64':'pending','USB':'unchanged','broader_M15_1':'pending','production_release_approved':False}
(E/'verified-results.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')
text=f'''ZunoOS input languages and top-right controls — verified feature results
{result['date']}

Top-right controls:
Network opens the existing network controls on demand.
Bluetooth opens an explicit "not configured" page; pairing is not implemented.
Keyboard opens Input languages. English (US) is primary; Hindi, Telugu, Tamil,
Kannada and Malayalam InScript layouts are optional. Choose with mouse or arrow
keys/Enter, then return to Files to type. The chosen layout survives reboot.

Typing and rendering:
The pinned existing xkb-data 2.42-1 database supplies us, in(deva), in(tel),
in(tam), in(kan), in(mal). It is not replaced or downloaded at runtime.
Pango/HarfBuzz render joined scripts and wrap text without splitting UTF-8
bytes. Five regular Noto Sans fonts and their full OFL notice are bundled.
The additional custom Telugu source can be considered later; it is not needed
for the included standard Telugu layout. These are physical InScript layouts,
not phonetic transliteration, predictive input or a mobile on-screen keyboard.
File names retain the existing ASCII restrictions; note contents support UTF-8.

Verified on both x86-64 and ARM64:
- Strict complete native C++ product/module builds and source identity checks.
- All six real XKB maps produce expected characters. Tested sample phrases have
  zero missing glyphs and intact Indic cluster boundaries in Pango.
- Real Weston 14.0.2 headless compositor: all selections; mode/owner checks;
  app uid993 path denial and root peer rejection; malformed/oversized commands;
  bounded idle-client expiry; symlink/FIFO/directory preference refusal;
  saved selection; clean teardown; SIGKILL/stale-socket recovery; preservation
  of an unrelated regular file placed at the socket path.
- The final R4 module is byte-identical to that headless-tested R3 module on
  each ABI. R4 repeats native rendering/keyboard tests after a UI-text cleanup.
- Six ordinary graphical QEMU cold boots (three per architecture), using normal
  initrds and no QA observer or shared QA payload. All six layouts are selected,
  used to type and save notes; all six notes are reopened after shutdown.
  A third boot independently selects all six layouts with Home/arrows/Enter.
- Wrong lock password rejected and correct Latin fixture password accepted
  while Malayalam remains selected. The development lock explicitly uses an
  English (US) password keyboard. A post-unlock note still contains Malayalam,
  proving the user's note layout was not replaced by the password decoder.
- Independent read-only encrypted-state audit proves exact UTF-8 bytes, uid996,
  mode0600 notes and one-byte .keyboard-layout=5. Existing private note remains.
- Installed font/wallpaper bytes and licenses verified. Kernel, package database,
  XKB database and eight retained project ELFs remain unchanged. New C++ roles
  and the small compositor keyboard module are explicitly verified exceptions.

Footprint:
Five fonts plus license: {font_bytes:,} bytes.
Module: ARM64 {rows['arm64']['product']['keyboard_module']['bytes']:,} bytes;
x86-64 {rows['amd64']['product']['keyboard_module']['bytes']:,} bytes.
Compressed root growth over M14.10, including the wallpaper library:
ARM64 {rows['arm64']['root']['root_growth_bytes']:,} bytes;
x86-64 {rows['amd64']['root']['root_growth_bytes']:,} bytes.
No extra resident service or runtime package is added. Pango is newly used;
this does not imply zero extra process memory. Whole-system RAM/CPU and boot
performance are not measured or claimed by this feature run.

Storage and limits:
HD2 profiles: build/m151-input-v4-arm64 and build/m151-input-v4-amd64.
Earlier source/compile attempts and SDK snapshots remain preserved. The initial
module compile error in listener cleanup was corrected. Startup state refresh
uses Wayland keymap receipt, without a polling timer. Socket recovery is tested.
This plugin uses a pinned exported private Weston14 ABI; compositor upgrades
require rebuild and requalification. No new Windows/macOS typing qualification.
Full M15.1 regression/resource/release qualification is still pending.
Physical ARM64 remains pending. The USB has not been changed.

Open-source references:
https://xkeyboard-config.freedesktop.org/about/
https://github.com/notofonts/noto-fonts
https://packages.debian.org/trixie/fonts-noto-core
See evidence/m15.1-input-v1/opensource for source hashes and copyright notices.
'''
Path('docs/M15.1-input-status-results.txt').write_text(text)
print('INPUT_FEATURE_RESULTS_VERIFIED')
