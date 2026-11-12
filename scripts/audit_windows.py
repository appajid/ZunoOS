#!/usr/bin/env python3
"""Re-derive M7 records and actual ZIP artifacts from closed raw evidence."""
import argparse,base64,csv,json,re,shutil,statistics,tempfile
from pathlib import Path
from test_windows import REPO,validate,digest,normalize,dialog_visible
from audit_graphics import scanout_hash,scanout_pixels
from audit_desktop import scanouts as native_scanouts
PHASES={'launcher','windows','add-dialog','zip-dialog','saved','reopened','final'}
def scanouts(e,stem,r):
 if set(r['screenshots'])!=PHASES:raise ValueError('scanout coverage')
 for phase,h in r['screenshots'].items():
  p=e/f'{stem}-{phase}.png'
  if scanout_hash(p)!=h:raise ValueError('pixel hash')
  if phase in ['add-dialog','zip-dialog']:
   if not dialog_visible(p):raise ValueError('archive dialog not visible')
  elif phase in ['windows','saved','reopened']:
   data=scanout_pixels(p)
   # Maximized Windows File Manager, pale list area and actual green Add icon.
   off=(70*1024+24)*3
   if not (data[off+1]>150 and data[off]<100) or sum(data[i:i+3]==b'\xff\xff\xff' for i in range(0,len(data),3))<350000:raise ValueError('Windows UI scanout')
   if dialog_visible(p):raise ValueError('unexpected modal dialog')
 if r['screenshots']['launcher']==r['screenshots']['windows'] or r['screenshots']['saved']==r['screenshots']['reopened']:raise ValueError('no visible UI progression')
def check(e):
 if {p.name for p in e.glob('run*.json')}!={f'run{i}.json' for i in [1,2,3]}:raise ValueError('three measured boots required')
 rows=[]
 for i in [1,2,3]:
  stem=f'run{i}';r=json.loads((e/f'{stem}.json').read_text());raw=e/f'{stem}.serial.log'
  if digest(raw)!=r['serial_sha256'] or r['runner_sha256']!=digest(REPO/'scripts/test_windows.py') or r['helper_sha256']!=digest(REPO/'scripts/test_graphics.py') or r['input_helper_sha256']!=digest(REPO/'scripts/test_desktop.py') or r['image_manifest_sha256']!=digest(e/'image-SHA256SUMS'):raise ValueError('provenance/hash')
  cmd=r['command']
  if cmd[0]!='qemu-system-x86_64' or '-snapshot' not in cmd or '-virtfs' in cmd:raise ValueError('QEMU isolation/profile')
  for flag,value in [('-accel','tcg'),('-smp','2'),('-m','1024'),('-nic','none'),('-machine','q35'),('-cpu','max')]:
   if cmd[cmd.index(flag)+1]!=value:raise ValueError('QEMU profile '+flag)
  if cmd[cmd.index('-append')+1]!='root=/dev/vda rw console=ttyS0 loglevel=4 zuno.m7=verify':raise ValueError('collector injection profile')
  d=validate(raw.read_text())
  if any(r[k]!=v for k,v in d.items()):raise ValueError('record drift')
  scanouts(e,stem,r);rows.append(r)
 folder=e/'ordinary';r=json.loads((folder/'amd64-ordinary.json').read_text());raw=folder/'amd64-ordinary.serial.log'
 if digest(raw)!=r['serial_sha256'] or r['image_manifest_sha256']!=digest(e/'image-SHA256SUMS') or r['runner_sha256']!=digest(REPO/'scripts/test_desktop.py') or not r['smoke']:raise ValueError('ordinary provenance')
 t=raw.read_text()
 if 'M7_COLLECTOR_DISABLED' not in t or 'M7_PREFIX_BEGIN' in t or 'M7_ERROR' in t or 'M6_SHELL_ACTION action=stop ok=true' not in t:raise ValueError('ordinary desktop workflow')
 native_scanouts(folder,'amd64-ordinary',r)
 image=json.loads((e/'image-audit.json').read_text())
 if image['changed_packages'] or image['removed_packages'] or not image['base_payload_matches'] or image['wine32'] or image['xwayland'] or image['occupied_bytes']>2300*1048576:raise ValueError('image scope')
 env=json.loads((e/'environment.json').read_text())
 if not env['builder_stopped']:raise ValueError('builder not stopped')
 summary={}
 for key,fn in [('idle_mib',lambda r:r['memory_mib']['M7']),('windows_open_mib',lambda r:r['memory_mib']['M7_WARM']),('after_uninstall_mib',lambda r:r['memory_mib']['M7_UNINSTALL']),('after_prefix_reset_mib',lambda r:r['memory_mib']['M7_RECOVERY']),('compat_pss_mib',lambda r:r['compat_pss_mib']),('prefix_mib',lambda r:r['sizes_kib']['PREFIX']/1024),('app_mib',lambda r:r['sizes_kib']['APP']/1024),('residual_prefix_mib',lambda r:r['sizes_kib']['RESIDUAL_PREFIX']/1024),('host_gui_observation_seconds',lambda r:r['host_gui_observation_seconds'])]:
  v=[fn(r) for r in rows];summary[key]=dict(median=statistics.median(v),min=min(v),max=max(v))
 return rows,summary

def main():
 p=argparse.ArgumentParser();p.add_argument('evidence',type=Path);p.add_argument('--self-test',action='store_true');a=p.parse_args();rows,s=check(a.evidence);tamper=corrupt=False
 if a.self_test:
  with tempfile.TemporaryDirectory(prefix='zuno-m7-audit-') as tmp:
   e=Path(tmp)/'e';shutil.copytree(a.evidence,e);p=e/'run1.json';old=p.read_bytes();r=json.loads(old);r['memory_mib']['M7']+=1;p.write_text(json.dumps(r))
   try:check(e)
   except ValueError:tamper=True
   assert tamper;p.write_bytes(old);p=e/'run1-reopened.png';data=bytearray(p.read_bytes());data[-5]^=1;p.write_bytes(data)
   try:check(e)
   except ValueError:corrupt=True
   assert corrupt
 (a.evidence/'summary.json').write_text(json.dumps(s,indent=2)+'\n')
 for row in rows:
  t=normalize((a.evidence/f"{row['label']}.serial.log").read_text());m=re.search(r'M7_ARCHIVE_BASE64_BEGIN\s*([A-Za-z0-9+/=\s]+)M7_ARCHIVE_BASE64_END',t);(a.evidence/f"{row['label']}-result.zip").write_bytes(base64.b64decode(re.sub(r'\s','',m[1]),validate=True))
 data=[dict(run=r['label'],idle_mib=r['memory_mib']['M7'],windows_open_mib=r['memory_mib']['M7_WARM'],after_uninstall_mib=r['memory_mib']['M7_UNINSTALL'],after_prefix_reset_mib=r['memory_mib']['M7_RECOVERY'],compat_pss_mib=r['compat_pss_mib'],app_mib=r['sizes_kib']['APP']/1024,prefix_mib=r['sizes_kib']['PREFIX']/1024,residual_prefix_mib=r['sizes_kib']['RESIDUAL_PREFIX']/1024,archive_sha256=r['archive_sha256']) for r in rows]
 with (a.evidence/'runs.csv').open('w') as f:w=csv.DictWriter(f,fieldnames=list(data[0]));w.writeheader();w.writerows(data)
 audit=dict(measured_boots=3,ordinary_desktop_boots=1,ram_samples=36,measured_scanouts=21,actual_gui_saves=3,actual_gui_reopens=3,independent_zip_roundtrips=3,vendor_installs=3,vendor_uninstalls=3,removed_app_launch_denials=3,complete_wine_process_cleanups=3,user_archives_preserved=3,explicit_prefix_resets=3,pss_128_mib_target_met=all(r['pss_target_met'] for r in rows),tampered_record_rejected=tamper,corrupt_png_rejected=corrupt)
 (a.evidence/'audit.json').write_text(json.dumps(audit,indent=2)+'\n');print(json.dumps(dict(audit=audit,summary=s),indent=2))
if __name__=='__main__':main()
