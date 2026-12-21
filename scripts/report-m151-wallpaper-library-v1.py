from pathlib import Path
import json,hashlib,datetime
E=Path('evidence/m15.1-wallpaper-library-v1');sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
for p,h in json.loads((E/'runtime-inputs.json').read_text()).items():assert sha(p)==h,p
assets=json.loads(Path('assets/wallpapers/library-v1/manifest.json').read_text());products=json.loads((E/'native-product-sizes.json').read_text());rows={};refs={}
for a in ['arm64','amd64']:
 assert (E/f'{a}-native.exit').read_text().strip()=='0'
 assert 'M151_WALLPAPER_LIBRARY_PASS' in (E/f'{a}-native.log').read_text()
 for boot in [1,2]:
  p=E/f'{a}-boot{boot}.json';r=json.loads(p.read_text());assert r['result']=='verified';serial=E/f'{a}-boot{boot}.serial.log';assert sha(serial)==r['serial_sha256'];s=serial.read_text(errors='replace')
  for bad in ['Kernel panic','Segmentation fault','segfault at','Out of memory: Killed process','BUG: finalizing a layer','status=11/SEGV','M12_AGENT_READY','M147_DIAGNOSTIC_TOOLS','M12LoginPassword42','M12UserUnlockPassword']:assert bad not in s,(a,bad)
  assert 'AUTH_SUCCESS' in s and 'reboot: Power down' in s
  if boot==1:
   for i in range(10):assert f'ZUNO_M151_WALLPAPER_SAVE id={i} ok=1' in s
  else:assert 'ZUNO_M151_WALLPAPER id=9 ok=1' in s and 'ZUNO_M151_WALLPAPER_SAVE' not in s
  refs[str(p)]=sha(p)
 for label in ['private-state-audit','root-component-audit']:
  p=E/f'{a}-{label}.json';r=json.loads(p.read_text());assert r['result']=='verified';refs[str(p)]=sha(p)
 rows[a]={'native':products[a],'qemu_cold_boots':2,'private_persistence':json.loads((E/f'{a}-private-state-audit.json').read_text()),'root':json.loads((E/f'{a}-root-component-audit.json').read_text())}
assert json.loads((E/'visual-review.json').read_text())['result']=='verified'
result={'status':'wallpaper library feature verified','date':datetime.datetime.now().astimezone().isoformat(),'scope':'ten-image native wallpaper picker; not M15.1 milestone acceptance or release qualification','images':10,'assets_bytes':assets['total_bytes'],'display_resolution':[1280,720],'thumbnail_resolution':[160,90],'cache_pixel_buffer_bytes':{'one_selected_image':1280*720*4,'all_ten_thumbnails':10*160*90*4},'memory_scope':'calculated Cairo pixel buffers only; excludes JPEG decoder scratch memory and all other process/OS memory; no whole-system RAM/CPU measurement in this feature run','results':rows,'evidence':refs,'physical_ARM64':'pending','USB':'unchanged','broader_M15_1_qualification':'pending','windows_macOS_compatibility':'not tested by this feature','production_release_approved':False}
(E/'verified-results.json').write_text(json.dumps(result,indent=2)+'\n')
text=f'''ZunoOS wallpaper library — verified feature results
{result['date']}

Seven supplied photos plus the three earlier wallpapers are available in the
native wallpaper library. Open File > Wallpaper library (F6), or Appearance >
Wallpaper library. Click a thumbnail to apply; arrow keys browse and Enter
applies. Esc returns to Appearance. Selection is saved automatically and used
on both the desktop and the lock screen. Light/Dark remains independent.

Verified on x86-64 and ARM64:
- Strict native C++ build; all ten full images/thumbnails decoded successfully.
- Mouse selection, keyboard first/last selection, saved preference and reopening.
- Light/Dark gallery rendering at 800/1024 pixels wide.
- Invalid, truncated, wrong-dimension, symlink and FIFO image refusal.
- Two real QEMU cold boots per architecture, no QA observer/share: all ten
  mouse selections, keyboard selection, lock/unlock, ordinary poweroff, and
  the selected Taj Mahal image restored on the second boot.
- Independent read-only decrypted audit: .wallpaper is byte 9, uid 996,
  mode 0600, one link. Inherited private note is unchanged.
- All 20 installed JPEG assets match the prepared source bytes. Existing
  package database, kernel and eight retained project ELFs are unchanged.
  Three C++ desktop roles and the sample app use the new verified product.

Footprint:
- All ten wallpapers plus ten thumbnails: {assets['total_bytes']:,} bytes.
- Only one full-size 1280x720 image remains cached (3,686,400 pixel-buffer bytes).
- All ten 160x90 thumbnails use 576,000 pixel-buffer bytes combined.
- These buffer sizes are calculated allocations, not whole-process/OS memory
  measurements; transient JPEG decoder memory is additional.
- Compressed root growth: ARM64 {rows['arm64']['root']['root_growth_bytes']:,} bytes;
  x86-64 {rows['amd64']['root']['root_growth_bytes']:,} bytes over M14.10.
- Existing runtime JPEG library reused; no target package was added.
- x86 SDK initially lacked JPEG development headers. That failed attempt is
  preserved; the matching compiler-only package was installed and tests rerun.

Storage:
Originals: /Volumes/Macintosh HD2/ZunoOS/wallpaper-sources/user-library-v1
Test profiles: /Volumes/Macintosh HD2/ZunoOS/build/m151-wallpaper-library-v1-*
Original Downloads files were not modified. Display derivatives use a centre
crop to 16:9; the full-resolution originals are preserved separately.

Limits:
This is wallpaper-feature verification, not closure of the broader M15.1 UI
milestone. Full milestone regression/resource acceptance remains pending.
Physical ARM64 and current physical-hardware qualification remain pending.
The USB is unchanged. No public Alpha/Beta or compatibility claim is made.
'''
Path('docs/M15.1-wallpaper-library-results.txt').write_text(text)
print('WALLPAPER_FEATURE_RESULTS_VERIFIED')
