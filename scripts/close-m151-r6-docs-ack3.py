from pathlib import Path
import json
r=json.loads(Path('evidence/m15.1-r6/verified-results.json').read_text());assert r['status']=='M15.1 polished native skins verified'
s="""

M15.1 integrated native desktop qualification verified on x86-64/ARM64 in eighteen
QEMU workflows, including ordinary save/cold/bare-flag and diagnostic regression,
recovery/signed update/fallback/refusal. Canonical HD2 profiles build/m151-r6-*
and matching stages; evidence/m15.1-r6/verified-results.json. Preserve immutable
masters/cases/linked cold boots/bundles/tools and all original paths. Earlier
full R1-R3/R5 and preflight attempts remain rejected/retained; full R4 unstarted.
R5 completed ARM flows but its 800x680 gallery overlap prevented acceptance.
R6 fixes gallery bounds and English Compose. Native raster tests cover 800x680;
actual QEMU gallery/UTF8 checks use supported 1024x768. A retained ARM 800x680
desktop pilot was correctly refused by the existing shell minimum; its failed
status/log/disk remain unchanged. See reproduction followup for queue5/audit3/
acceptance8, skin controller4 and supported-display/pointer2 controllers; original runtime.exit=1 is not
accepted. The initial x86 update controller missed a first absolute-tablet click before
staging. A pointer-priming test correction uses fresh suffixed x86 cases;
no product/payload change. The first fallback retry then exposed an old page
acknowledgement after reboot; ack3 uses a fresh Ctrl+1 acknowledgement for report
reopen and captures failure screenshots. A fresh badboot-r3 completes that path.
All earlier failed aggregate statuses and disks are retained; no OS pointer fix
or physical pointer qualification is claimed from this controller correction.
Final aggregate success is recorded in runtime-r3.exit for each ABI, with
compiler-continuation2.exit for the completed independent audit queue.
Final source preflight R9 both ABIs; test-only F6 assertion now matches the
wallpaper library. No old sources/recipes are repurposed as accepted bytes.
Wallpaper library/fonts/input module and compact menu/actual Settings list
integrated; no new daemon/package. Existing Rust controls/updater/kernel/normal
initrd/drivers/teardown compositor unchanged. Source/config/font/license/asset/
native/payload/user/report/credential/identity/GPT/slot/boot audits, resource
gates, screenshot review, double artifact reads/freeze, clean compiler/container
checks and verified local publication precede acceptance. See M15.1-results.txt
for measurements and exact scope. Physical ARM64/current ThinkPad pending; USB
unchanged. Alpha/Beta/production approval, fresh credentials/trust, full ordinary
A-side installation and full login lifecycle remain open. No new Windows/macOS/
mobile/hardware/suspend qualification.
"""
for name in ['AGENTS.md','docs/milestones.md']:
 with Path(name).open('a') as f:f.write(s)
