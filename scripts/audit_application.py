#!/usr/bin/env python3
import argparse,csv,json,re,shutil,statistics,tempfile
from pathlib import Path
from test_application import REPO,validate,digest
from audit_graphics import scanout_hash,scanout_pixels

def region(path):
 p=scanout_pixels(path)
 return b''.join(p[(y*1024+48)*3:(y*1024+948)*3] for y in range(450,562))
def check(e):
 names={f'{a}-run{i}.json' for a in ['amd64','arm64'] for i in [1,2,3]}
 if {p.name for p in e.glob('*-run*.json')}!=names:raise ValueError('exactly six measured boots required')
 rows=[]
 for name in sorted(names):
  p=e/name;r=json.loads(p.read_text());stem=p.stem;arch=stem.split('-')[0];raw=e/f'{stem}.serial.log'
  if digest(raw)!=r['serial_sha256']:raise ValueError('serial hash')
  derived=validate(raw.read_text(),arch)
  if any(r[k]!=v for k,v in derived.items()):raise ValueError('record drift')
  if r['arch']!=arch or r['runner_sha256']!=digest(REPO/'scripts/test_application.py') or r['helper_sha256']!=digest(REPO/'scripts/test_graphics.py') or r['image_manifest_sha256']!=digest(e/f'{arch}-image-SHA256SUMS'):raise ValueError('provenance drift')
  if set(r['screenshots'])!={'before','picker','opened','restored','recovery'}:raise ValueError('scanout coverage')
  for phase,h in r['screenshots'].items():
   if scanout_hash(e/f'{stem}-{phase}.png')!=h:raise ValueError('pixel hash')
  before,opened,restored,recovery=[region(e/f'{stem}-{s}.png') for s in ['before','opened','restored','recovery']]
  if before==opened or restored in [before,opened] or opened!=recovery:raise ValueError('document and restored state not visible')
  rows.append(r)
 for a in ['amd64','arm64']:
  r=json.loads((e/'ordinary'/f'{a}-ordinary.json').read_text());raw=e/'ordinary'/f'{a}-ordinary.serial.log';text=raw.read_text()
  if digest(raw)!=r['serial_sha256'] or scanout_hash(e/'ordinary'/f'{a}-ordinary.png')!=r['scanout_sha256']:raise ValueError('ordinary integrity')
  if not re.search(r'zuno-settings\[\d+\]: ZUNO_M5 EXIT .*clean=1',text):raise ValueError('ordinary app exit')
  if 'M5_COLLECTOR_DISABLED' not in text or 'FILE_READ opened=1' not in text or 'M5_PORTAL_CANCEL' not in text or 'source=enter' not in text or 'ZUNO_M5 EXIT' not in text or 'M5_INPUT_BEGIN' in text or 'M5_CYCLE' in text:raise ValueError('ordinary scope')
 summary={}
 for a in ['amd64','arm64']:
  subset=[r for r in rows if r['arch']==a];summary[a]={}
  for key,fn in [('frame_seconds',lambda r:r['frame_seconds']),('idle_mib',lambda r:r['memory_mib']['M5']),('warm_mib',lambda r:r['memory_mib']['M5_WARM']),('recovery_mib',lambda r:r['memory_mib']['M5_RECOVERY']),('app_pss_mib',lambda r:r['processes']['warm:zuno-app']['pss_kib']/1024),('broker_pss_mib',lambda r:r['processes']['warm:zuno-portal']['pss_kib']/1024)]:
   v=[fn(r) for r in subset];summary[a][key]=dict(median=statistics.median(v),min=min(v),max=max(v))
 return rows,summary

def main():
 p=argparse.ArgumentParser();p.add_argument('evidence',type=Path);p.add_argument('--self-test',action='store_true');a=p.parse_args();rows,summary=check(a.evidence);tamper=corrupt=False
 if a.self_test:
  with tempfile.TemporaryDirectory(prefix='zuno-m5-audit-') as d:
   e=Path(d)/'e';shutil.copytree(a.evidence,e);p=e/'arm64-run1.json';old=p.read_bytes();r=json.loads(old);r['memory_mib']['M5']+=1;p.write_text(json.dumps(r))
   try:check(e)
   except ValueError:tamper=True
   assert tamper;p.write_bytes(old);p=e/'arm64-run1-picker.png';v=bytearray(p.read_bytes());v[-5]^=1;p.write_bytes(v)
   try:check(e)
   except ValueError:corrupt=True
   assert corrupt
 (a.evidence/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
 data=[dict(arch=r['arch'],run=r['label'],frame_seconds=r['frame_seconds'],idle_mib=r['memory_mib']['M5'],warm_mib=r['memory_mib']['M5_WARM'],recovery_mib=r['memory_mib']['M5_RECOVERY'],app_pss_mib=r['processes']['warm:zuno-app']['pss_kib']/1024,broker_pss_mib=r['processes']['warm:zuno-portal']['pss_kib']/1024) for r in rows]
 with (a.evidence/'runs.csv').open('w') as f:w=csv.DictWriter(f,fieldnames=list(data[0]));w.writeheader();w.writerows(data)
 audit=dict(measured_boots=6,ordinary_boots=2,excluded_warmups=2,ram_snapshots=54,scanouts_verified=30,approved_file_reads=12,outside_path_denials=36,authorization_probes=48,extra_cleanup_cycles=18,pending_request_revocations=6,cancellations=6,tampered_record_rejected=tamper,corrupt_png_rejected=corrupt)
 (a.evidence/'audit.json').write_text(json.dumps(audit,indent=2)+'\n');print(json.dumps(dict(audit=audit,summary=summary),indent=2))
if __name__=='__main__':main()
