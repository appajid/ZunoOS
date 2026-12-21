#!/usr/bin/env python3
"""Read observations only; do not infer acceptance from missing evidence."""
import re,json,statistics,argparse
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('arch',choices=['arm64','amd64']);a=p.parse_args();ev=Path('evidence/m11/final-native-regression');samples=[];cpu=[];frames=[];first_samples=[];frame_by_log={}
logs=sorted((ev/f'{a.arch}-saved-bootlogs').glob('*.log'));assert len(logs)==3
for f in logs:
 t=f.read_text();assert not t.split('\nFAILED_UNITS\n',1)[1].split('\nKERNEL_LOG\n',1)[0].strip(),'failed boot units';stats=[]
 for i,part in enumerate(t.split('M8_IDLE_SAMPLE=')[1:]):
  v={k:int(x) for k,x in re.findall(r'\b(MemTotal|MemAvailable):\s+(\d+)',part)};samples.append((v['MemTotal']-v['MemAvailable'])/1024)
  if i==0:first_samples.append(float(re.search(r'uptime=([0-9.]+)',part)[1]))
  stats.append([int(x) for x in re.search(r'^cpu\s+([\d ]+)$',part,re.M)[1].split()[:8]])
 for x,y in zip(stats,stats[1:]):
  d=[b-a for a,b in zip(x,y)];cpu.append(100*(sum(d)-d[3]-d[4])/sum(d))
for i in [1,2,3]:
 t=(ev/f'{a.arch}-boot{i}.serial.log').read_text();frame=float(re.search(r'ZUNO_M8 FRAME mono=([0-9.]+)',t)[1]);frames.append(frame);name=Path(re.search(r'M8_INVENTORY_SAVED path=([^ ;\s]+)',t)[1]).name;frame_by_log[name]=frame
assert len(samples)==9 and len(cpu)==6
assert all(u>=frame_by_log[f.name] for f,u in zip(logs,first_samples)), 'idle sample predates visible desktop'
baseline=json.loads(Path('evidence/m10-release/verified-results.json').read_text())['results'][a.arch]['normal_resources']['median_mib'];delta=statistics.median(samples)-baseline
assert delta<=32 and max(cpu)<=3
scan=[int(x) for x in re.findall(r'ZUNO_M102 SEARCH [^\n]*scan_us=(\d+)',(ev/f'{a.arch}-boot1.serial.log').read_text())];assert scan and max(scan)<=500000
r={'arch':a.arch,'idle_ram_mib':samples,'median_mib':statistics.median(samples),'m110_median_mib':baseline,'delta_mib':delta,'idle_cpu_percent':cpu,'first_frame_monotonic_s':frames,'first_sample_uptimes_s':first_samples,'frame_seconds_by_bootlog':frame_by_log,'all_samples_after_first_frame':True,'native_90_file_scan_max_us':max(scan),'scope':'QEMU on external USB APFS Macintosh HD2 under build/test I/O; observations are not controlled boot-speed benchmarks; standard-discovery broker measured separately'}
(ev/f'{a.arch}-resource-observations.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r,indent=2))
