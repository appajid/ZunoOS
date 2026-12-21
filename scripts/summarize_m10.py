#!/usr/bin/env python3
"""Require raw GUI, storage and filesystem-test evidence before reporting M10.1."""
import json,re,hashlib,statistics
from pathlib import Path
repo=Path(__file__).resolve().parents[1];ev=repo/'evidence/m10'
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
results={}
for arch in ['arm64','amd64']:
 r=json.loads((ev/f'{arch}-workflow.json').read_text());audit=json.loads((ev/f'{arch}-state-audit.json').read_text());assert audit['result']=='verified' and r['boots']==2
 for name,digest in r['serial_sha256'].items():assert sha(ev/name)==digest
 text=(ev/f'{arch}-boot1.serial.log').read_text();after=text.split('FILE_ACTION kind=5 ok=0',1)[1];assert re.search(r'FILE_SELECTION index=(\d+)',after)[1]=='90','rejected save reset selection'
 assert 'M10_FILES_VERIFIED checks=28' in (ev/f'selection-build-{arch}.log').read_text()
 samples=[];cpu=[];pss=[]
 for p in sorted((ev/f'{arch}-saved-bootlogs').glob('*.log')):
  log=p.read_text();parts=log.split('M8_IDLE_SAMPLE=')[1:];assert len(parts)==3;stats=[]
  for part in parts:
   values={k:int(v) for k,v in re.findall(r'\b(MemTotal|MemAvailable):\s+(\d+)',part)};samples.append((values['MemTotal']-values['MemAvailable'])/1024)
   fields=re.search(r'^cpu\s+([\d ]+)$',part,re.M)[1].split();stats.append([int(x) for x in fields[:8]])
  for a,b in zip(stats,stats[1:]):
   ds=[y-x for x,y in zip(a,b)];cpu.append(100*(sum(ds)-ds[3]-ds[4])/sum(ds))
  for section in log.split('M8_PROCESS ')[1:]:
   m=re.search(r'^Pss:\s+(\d+) kB',section,re.M)
   if m:pss.append({'name':section.split()[0],'mib':int(m[1])/1024})
 assert len(samples)==6
 frames=[]
 for boot in [1,2]:frames.append(float(re.search(r'ZUNO_M8 FRAME mono=([\d.]+)',(ev/f'{arch}-boot{boot}.serial.log').read_text())[1]))
 binary=repo/f'build/m10-{arch}/zuno-settings';assert sha(binary)==audit['native_image_binary_sha256']
 base=repo/f'build/m8-{arch}/zuno-settings'
 results[arch]={'gui_checks':len(r['checks']),'boots':2,'filesystem_checks':28,'native_bytes':binary.stat().st_size,'prior_m8_native_bytes':base.stat().st_size,'native_sha256':sha(binary),'idle_ram_mib_samples':[round(x,2) for x in samples],'idle_ram_median_mib':round(statistics.median(samples),2),'idle_cpu_busy_percent':[round(x,2) for x in cpu],'first_frame_monotonic_s':frames,'selected_process_pss':pss,'persistence_audit':audit,'serial_sha256':r['serial_sha256']}
report={'status':'M10.1 verified in QEMU; M10 remains open','date':'2026-11-14','physical_arm64':'pending','usb':'unchanged','profiles':'mutable M8-derived desktop fixtures; not integrated with signed M9 slots','results':results,'reference':'https://flowos.veloticstudios.com/','limitations':['one-session immediate Trash undo only','activity feedback only, no external notification protocol','no authenticated screen lock','no full IME or accessibility interface certification','1024x768 QEMU workflow, additional scaling remains open','8 KiB text-preview/new-file workflow; no overwrite editor','512-entry list / 4096 directory-entry scan caps']}
(ev/'verified-results.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
