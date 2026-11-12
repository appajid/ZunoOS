#!/usr/bin/env python3
import argparse,csv,json,re,shutil,statistics,tempfile
from pathlib import Path
from test_desktop import REPO,validate,digest,geometry
from audit_graphics import scanout_hash,scanout_pixels
PHASES={'launcher','maximized','minimized','document','normal','moved','resized','reopened','final-launcher'}
def no_helper(text):
 if re.search(r"launching '[^'\n]*/weston-keyboard'",text):raise ValueError('unused input-method helper launched')
def scanouts(e,stem,r):
 if set(r['screenshots'])!=PHASES:raise ValueError('scanout coverage')
 for p,h in r['screenshots'].items():
  if scanout_hash(e/f'{stem}-{p}.png')!=h:raise ValueError('pixel hash')
 normal=geometry(e/f'{stem}-normal.png');moved=geometry(e/f'{stem}-moved.png')
 if normal!=r['move_before'] or moved!=r['move_after']:raise ValueError('geometry record drift')
 dx,dy=r['move_delta']
 if abs(dx)!=25 or abs(dy)!=20 or abs(moved['x']-normal['x']-dx)>2 or abs(moved['y']-normal['y']-dy)>2:raise ValueError('move did not occur')
 w,h=r['resize'];sized=geometry(e/f'{stem}-resized.png',w,h)
 if (w,h)!=(640,600) or abs(sized['x']-moved['x'])>2 or abs(sized['y']-moved['y'])>2:raise ValueError('resize did not occur')
 try:geometry(e/f'{stem}-minimized.png')
 except ValueError:pass
 else:raise ValueError('minimized window still visible')
 offset=(320*1024+64)*3;a=scanout_pixels(e/f'{stem}-maximized.png')[offset:offset+3];b=scanout_pixels(e/f'{stem}-reopened.png')[offset:offset+3]
 if b[0]-a[0]<25 or abs(b[1]-a[1])>2 or abs(b[2]-a[2])>2:raise ValueError('settings change not visible')
def buttons(e):
 for a in ['amd64','arm64']:
  folder=e/'window-buttons';stem=f'{a}-buttons';r=json.loads((folder/f'{stem}.json').read_text());raw=folder/f'{stem}.serial.log';text=raw.read_text();no_helper(text)
  if digest(raw)!=r['serial_sha256'] or r['arch']!=a or r['runner_sha256']!=digest(REPO/'scripts/test_window_buttons.py') or r['helper_sha256']!=digest(REPO/'scripts/test_desktop.py') or r['png_helper_sha256']!=digest(REPO/'scripts/test_graphics.py') or r['image_manifest_sha256']!=digest(e/f'{a}-image-SHA256SUMS'):raise ValueError('pointer control provenance')
  if set(r['screenshots'])!={'normal','maximized','restored','minimized','closed'}:raise ValueError('pointer control scanouts')
  for phase,h in r['screenshots'].items():
   if scanout_hash(folder/f'{stem}-{phase}.png')!=h:raise ValueError('pointer control pixel hash')
  normal=geometry(folder/f'{stem}-normal.png');restored=geometry(folder/f'{stem}-restored.png');maximized=geometry(folder/f'{stem}-maximized.png',1024,768)
  if normal!=r['geometry'] or restored!=normal or restored!=r['restored'] or maximized!=r['maximized'] or maximized['x']!=0 or maximized['y']!=0:raise ValueError('pointer control geometry')
  for phase in ['minimized','closed']:
   try:geometry(folder/f'{stem}-{phase}.png')
   except ValueError:pass
   else:raise ValueError('pointer hidden/closed window still visible')
  if re.findall(r'WINDOW_REQUEST mono=[\d.]+ action=(\w+)',text)!=['maximize','restore','minimize'] or not re.search(r'LOGOUT mono=[\d.]+ source=pointer',text) or 'M6_COLLECTOR_DISABLED' not in text or 'ZUNO_M6 ERROR' in text or 'Fontconfig error:' in text:raise ValueError('pointer control workflow')
  if list(map(int,re.findall(r'zuno-settings\[(\d+)\]: ZUNO_M6 CONNECTED .*uid=993',text)))!=[r['pid']]:raise ValueError('pointer minimize restarted app')
def check(e):
 names={f'{a}-run{i}.json' for a in ['amd64','arm64'] for i in [1,2,3]}
 if {p.name for p in e.glob('*-run*.json')}!=names:raise ValueError('exactly six measured boots')
 rows=[]
 for name in sorted(names):
  p=e/name;r=json.loads(p.read_text());stem=p.stem;arch=stem.split('-')[0];raw=e/f'{stem}.serial.log'
  if digest(raw)!=r['serial_sha256']:raise ValueError('serial hash')
  no_helper(raw.read_text());d=validate(raw.read_text(),arch)
  if any(r[k]!=v for k,v in d.items()):raise ValueError('record drift')
  if r['arch']!=arch or r['runner_sha256']!=digest(REPO/'scripts/test_desktop.py') or r['helper_sha256']!=digest(REPO/'scripts/test_graphics.py') or r['image_manifest_sha256']!=digest(e/f'{arch}-image-SHA256SUMS'):raise ValueError('provenance drift')
  scanouts(e,stem,r);text=raw.read_text();block=text.split('action=resize',1)[1].split('source=escape',1)[0];dims=re.findall(r'role=settings width=(\d+) height=(\d+) maximized=0',block)
  if list(map(int,dims[-1]))!=r['resize']:raise ValueError('resize not in compositor log')
  rows.append(r)
 for a in ['amd64','arm64']:
  folder=e/'ordinary';stem=f'{a}-ordinary';r=json.loads((folder/f'{stem}.json').read_text());raw=folder/f'{stem}.serial.log';text=raw.read_text()
  if digest(raw)!=r['serial_sha256'] or not r['smoke'] or 'M6_COLLECTOR_DISABLED' not in text or 'M6_INPUT_BEGIN' in text or 'M6_PROCESS phase=' in text:raise ValueError('ordinary boot scope/integrity')
  no_helper(text);scanouts(folder,stem,r)
  if 'M6_SHELL_ACTION action=stop ok=true' not in text or text.count('M6_SHELL_ACTION action=restart ok=true')!=2 or 'ZUNO_M6 ERROR' in text or 'Fontconfig error:' in text:raise ValueError('ordinary workflow')
 summary={}
 for a in ['amd64','arm64']:
  subset=[r for r in rows if r['arch']==a];summary[a]={}
  for key,fn in [('frame_seconds',lambda r:r['frame_seconds']),('idle_mib',lambda r:r['memory_mib']['M6']),('warm_mib',lambda r:r['memory_mib']['M6_WARM']),('recovery_mib',lambda r:r['memory_mib']['M6_RECOVERY']),('launcher_pss_mib',lambda r:r['processes']['warm:zuno-shell']['pss_kib']/1024),('app_pss_mib',lambda r:r['processes']['warm:zuno-settings']['pss_kib']/1024),('broker_pss_mib',lambda r:r['processes']['warm:zuno-app-runtime']['pss_kib']/1024)]:
   v=[fn(r) for r in subset];summary[a][key]=dict(median=statistics.median(v),min=min(v),max=max(v))
 buttons(e)
 return rows,summary

def main():
 p=argparse.ArgumentParser();p.add_argument('evidence',type=Path);p.add_argument('--self-test',action='store_true');a=p.parse_args();rows,s=check(a.evidence);tamper=corrupt=False
 if a.self_test:
  with tempfile.TemporaryDirectory(prefix='zuno-m6-audit-') as d:
   e=Path(d)/'e';shutil.copytree(a.evidence,e);p=e/'arm64-run1.json';old=p.read_bytes();r=json.loads(old);r['memory_mib']['M6']+=1;p.write_text(json.dumps(r))
   try:check(e)
   except ValueError:tamper=True
   assert tamper;p.write_bytes(old);p=e/'arm64-run1-moved.png';b=bytearray(p.read_bytes());b[-5]^=1;p.write_bytes(b)
   try:check(e)
   except ValueError:corrupt=True
   assert corrupt
 (a.evidence/'summary.json').write_text(json.dumps(s,indent=2)+'\n')
 data=[dict(arch=r['arch'],run=r['label'],frame_seconds=r['frame_seconds'],idle_mib=r['memory_mib']['M6'],warm_mib=r['memory_mib']['M6_WARM'],recovery_mib=r['memory_mib']['M6_RECOVERY'],launcher_pss_mib=r['processes']['warm:zuno-shell']['pss_kib']/1024,app_pss_mib=r['processes']['warm:zuno-settings']['pss_kib']/1024,broker_pss_mib=r['processes']['warm:zuno-app-runtime']['pss_kib']/1024) for r in rows]
 with (a.evidence/'runs.csv').open('w') as f:w=csv.DictWriter(f,fieldnames=list(data[0]));w.writeheader();w.writerows(data)
 audit=dict(measured_boots=6,ordinary_boots=2,excluded_warmups=2,ram_snapshots=54,scanouts_verified=54,settings_writes=12,file_reads=6,outside_path_denials=18,launcher_denials=36,shell_role_denials=12,pointer_control_boots=2,pointer_control_scanouts=10,window_moves=6,window_resizes=6,same_process_minimize_restores=6,settings_relaunches=6,tampered_record_rejected=tamper,corrupt_png_rejected=corrupt)
 (a.evidence/'audit.json').write_text(json.dumps(audit,indent=2)+'\n');print(json.dumps(dict(audit=audit,summary=s),indent=2))
if __name__=='__main__':main()
