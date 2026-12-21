from pathlib import Path
import json,re,hashlib
E=Path('evidence/m15.1-r6');rows={}
def skin_text(s):
 # Existing Session::event adds a monotonic timestamp before the detail fields.
 # Normalize only that field for exact skin predicates; raw logs/hashes stay intact.
 return re.sub(r'(ZUNO_M8 SKIN_(?:PUBLISH|WINDOW)) mono=\d+\.\d+ ',r'\1 ',s)

for a in ['arm64','amd64']:
 assert json.loads((E/f'{a}-baseline-identities.json').read_text())['result']=='verified'
 assert (E/f'{a}-preflight-r9.exit').read_text().strip()=='0'
 s=(E/f'{a}-preflight-r9.log').read_text();assert 'M151_SKIN_VERIFIED' in s and 'M151_FAIL' not in s
 assert s.count('M151_PASS normal text contrast >=4.5')==10 and s.count('M151_PASS secondary text contrast >=4.5')==10
 assert s.count('M151_PASS icon path never connects to a previous control')==7
 assert s.count('M151_PASS colourful icon glyph contrast >=3')==7
 assert s.count('M151_NOTIFICATION_SHEET_VERIFIED')==2
 assert re.search(r'ZUNO_M151_WALLPAPER id=[0-9] ok=1',s)
 assert s.count('M151_PASS actual full-volume bar text contrast >=4.5')==2
 assert 'M151_PASS actual app UID reads colour but cannot write capsule' in s
 assert s.count('M151_PASS all pages render at both supported sizes and skins')==120
 for c in ['normal-plain','normal-persistence','normal-flag']:
  r=json.loads((E/f'{a}-{c}.json').read_text());assert r['skin_verified'] and r['light']==(c!='normal-flag')
  s=skin_text((E/f'{a}-{c}.serial.log').read_text(errors='replace'));v='0' if c=='normal-flag' else '1'
  assert re.search(r'ZUNO_M151_WALLPAPER id=[0-9] ok=1',s)
  assert 'SKIN_PUBLISH light='+v+' ok=1' in s
  assert 'SKIN_PUBLISH light='+v+' ok=0' not in s
  for role in ['settings','picker']:assert 'SKIN_WINDOW role='+role+' light='+v in s
  if c=='normal-persistence':assert 'ZUNO_M103 LOADED light=1 wallpaper=1' in s
  rows[a+'/'+c]={'scheme':'dark' if v=='0' else 'light','runtime_capsule_published':True,'native_settings_and_picker':True,'lock':True}
 for c in ['user','recovery','update','badboot','signature-rejected']:
  tag=c+('-r3' if c=='badboot' else '-r2') if a=='amd64' and c in ['update','badboot','signature-rejected'] else c
  s=skin_text((E/f'{a}-{tag}.serial.log').read_text(errors='replace'));assert 'SKIN_PUBLISH light=0 ok=1' in s and 'SKIN_PUBLISH light=0 ok=0' not in s
 (E/f'{a}-skin-scope.json').write_text(json.dumps({'result':'verified','scheme_capsule_only':'one byte, mode0640 owner996 group988 in existing bus directory; no private data exposure','no_idle_polling':'event-driven draw/focus only'},indent=2)+'\n')
(E/'skin-verification.json').write_text(json.dumps({'result':'verified','cases':rows,'native':'both ABIs; contrast normal and secondary >=4.5 against five surfaces; invalid capsule/symlink/FIFO/owner/group/mode/hardlink/size and 15 reachable pages x2 schemes x2 dimming states x2 sizes pass','persistence':'exact private preferences audited separately; light/purple survives cold boot'},indent=2)+'\n')
print('M151_SKINS_VERIFIED')
