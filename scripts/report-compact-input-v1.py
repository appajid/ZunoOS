from pathlib import Path
import json,hashlib,datetime
from zoneinfo import ZoneInfo
E=Path('evidence/m15.1-input-menu-v1');Q=E/'qemu-r6c2'
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
for p,h in json.loads((E/'runtime-inputs-r6.json').read_text()).items():assert sha(p)==h,p
for manifest in ['controller-followup-inputs-r6c2.json','controller-followup-inputs-r6c3.json','controller-followup-inputs-r6c4.json']:
 for p,h in json.loads((E/manifest).read_text()).items():assert sha(p)==h,p
cold=json.loads((Q/'arm64-boot2-cold-persistence.json').read_text());assert cold['result']=='verified' and cold['clean_shutdown'] and cold['serial_sha256']==sha(Q/'arm64-boot2.serial.log')
assert json.loads((E/'compiled-source-provenance.json').read_text())['result']=='verified'
assert json.loads((E/'visual-review.json').read_text())['result']=='verified'
rows={}
for a in ['arm64','amd64']:
 for suffix in ['native-r6','layout-regression-r6','root-build-r6r2','audit']:
  assert (E/f'{a}-{suffix}.exit').read_text().strip()=='0',(a,suffix)
 assert json.loads((E/f'{a}-r6-bus-policy.json').read_text())['result']=='verified'
 for boot in ([1,4] if a=='arm64' else [1,2]):
  p=Q/f'{a}-boot{boot}.json';r=json.loads(p.read_text());assert r['result']=='verified'
  serial=Q/f'{a}-boot{boot}.serial.log';assert sha(serial)==r['serial_sha256'];s=serial.read_text(errors='replace')
  for bad in ['Kernel panic','Segmentation fault','segfault at','Out of memory: Killed process','BUG: finalizing a layer','status=11/SEGV','M12_AGENT_READY','M147_DIAGNOSTIC_TOOLS','M12LoginPassword42','M12UserUnlockPassword']:assert bad not in s,(a,boot,bad)
  for good in ['AUTH_DENIED','AUTH_SUCCESS','ZUNO_INPUT_STOPPED','reboot: Power down']:assert good in s,(a,boot,good)
  if boot==2:assert 'ZUNO_INPUT_READY selected=5 layouts=6' in s
 root=json.loads((E/f'{a}-root-audit.json').read_text());state=json.loads((E/f'{a}-private-state-audit.json').read_text());assert root['result']==state['result']=='verified'
 assembly=json.loads((E/f'{a}-assembly-r6c2.json' if a=='arm64' else E/f'{a}-assembly.json').read_text());assert assembly['slot_A_root_readback_sha256']==(E/f'{a}-root.sha256').read_text().split()[0]
 rows[a]={'product':json.loads((E/f'{a}-native-product.json').read_text()),'root_audit':root,'private_state':state,'completed_feature_workflows':2,'retained_additional_partial_boots':2 if a=='arm64' else 0}
r={'status':'compact input feature verified','date':datetime.datetime.now(ZoneInfo('Asia/Kolkata')).isoformat(),'scope':'compact input menu and System Settings keyboard section only; not full M15.1 or release acceptance','profiles':{'arm64':'build/m151-compact-v4-arm64','amd64':'build/m151-compact-v3-amd64'},'results':rows,'new_daemon':False,'new_runtime_package':False,'physical_ARM64':'pending','USB':'unchanged','whole_system_RAM_CPU_boot_benchmark':'not measured by this feature run'}
(E/'verified-results.json').write_text(json.dumps(r,indent=2,ensure_ascii=False)+'\n')
text=f'''ZunoOS compact input language selection — verified feature results
{r['date']}

Input languages now live in System Settings > Keyboard as a small six-row
selection list. The top-right keyboard icon opens a compact quick-switch menu
with a checkmark and Keyboard Settings entry. It overlays the current screen;
the former full-screen language-button page is removed. English (US) remains
primary, with Hindi, Telugu, Tamil, Kannada and Malayalam InScript available.
These are physical layouts, not phonetic transliteration or a mobile keyboard.

Verified on x86-64 and ARM64:
- Full native C++ builds, compact menu/model rendering in light and dark,
  minimum-height Settings layout, draft/focus preservation and six-layout
  XKB/Indic shaping/English-password decoding regression checks.
- Real session-bus policy tests with app UID993 and owner UID996, including
  typed selection/read, invalid messages, wrong identity/path/interface,
  ownership refusal, pending/rate limits and locked refusal/recovery.
- Four completed ordinary graphical QEMU feature workflows, two per ABI,
  plus two retained ARM64 partial controller runs with independently reviewed
  cold-persistence and restored portal-counter evidence, with no QA
  observer/share. Mouse and arrow-key selection; direct Keyboard Settings;
  normal Settings entry; maximize/restore; General/reduced-motion/file picker;
  wrong-password refusal and correct unlock; clean shutdown and cold persistence.
- Unsaved editor contents survive quick switching and a Settings round trip.
  Exact persisted UTF-8 notes independently verified through read-only encrypted
  disk audits, including Telugu/Hindi conjuncts and Malayalam text. Saved layout
  and notes retain private UID996/mode0600. Existing private note is intact.
- Installed root/policy/source audits: existing kernel, packages, compositor
  input module, fonts and wallpapers unchanged. Three native C++ desktop roles
  and their sample copy/manifests are updated. Only three narrowly scoped
  keyboard bus policy permissions are added; private backend socket unchanged.

Fixes during verification:
The first bus design shared a connection with Notifications and conflicted with
the existing destination policy. Separate connections in the same launcher
preserve both policies. The message size bound now matches the broker and an
8 KiB invalid request is refused without breaking later valid calls.
Real QEMU exposed Weston's reserved Alt+K binding. The colliding client shortcut
was removed; open the menu with its icon, then use arrows/Enter or the pointer.
The first R6 ARM controller also typed before the close animation returned
focus; the corrected controller waits actual focus, with unchanged product
bytes and a fresh ARM disk. A later ARM picker-focus timing partial retained
verified cold notes and selection; a further counter-restoration partial was stopped cleanly. A final clean
boot completed the workflow with focus-aware, persistent-counter checks. Earlier attempts and logs are retained and are
not counted as accepted runtime tests.

Footprint:
No new daemon, runtime package, font or wallpaper is added in this change.
'''
for a,v in rows.items():
 text+=f"{a}: shared native executable {v['product']['bytes']:,} bytes; compressed root growth over prior input feature {v['root_audit']['root_growth_over_input_v1_bytes']:,} bytes.\n"
text+='''The existing launcher gains one session-bus connection. This is not a zero-RAM
claim: whole-system RAM/CPU and boot-speed benchmarks were not run here.

Storage: both test profiles and verified publication are on Macintosh HD2.
Source, screenshots and reports remain in the project workspace. This verifies
the requested input UI feature only. Broader M15.1/release qualification and
physical ARM64 remain pending; USB unchanged. No new Windows/macOS/mobile or
physical hardware compatibility claim is made.
'''
Path('docs/M15.1-compact-input-results.txt').write_text(text)
print('COMPACT_INPUT_FEATURE_VERIFIED')
