#!/usr/bin/env python3
import json,re,sys
from pathlib import Path
p=Path(sys.argv[1]);s=p.read_text(errors='replace').replace('\r','');s=re.sub(r'^.*?m11-test-agent\[\d+\]: ','',s,flags=re.M)
s=re.sub(r'^(M11_(?:PROCSTAT|NATIVE_PROCSTAT))\s*\n(?=\d+ \()',r'\1 ',s,flags=re.M)
rows=[]
for b in s.split('M11_RESOURCES_BEGIN')[1:]:
 b=b.split('M11_RESOURCES_END')[0]
 def value(k):
  m=re.search(r'^'+k+r':\s+(\d+)',b,re.M);return int(m[1]) if m else None
 cpu=re.search(r'^cpu\s+([\d ]+)',b,re.M);upt=re.search(r'^(\d+\.\d+)\s+\d+\.\d+',b,re.M)
 processes={}
 for kind,pid,name,tail in re.findall(r'^M11_(PROCSTAT|NATIVE_PROCSTAT) (\d+) \((.*?)\) (.*)$',b,re.M):
  fields=tail.split();processes[pid]={'name':name,'kind':kind,'ticks':int(fields[11])+int(fields[12]),'start':int(fields[19])}
 rows.append({'processes':processes,'uptime':float(upt[1]) if upt else None,'used_mib':(value('MemTotal')-value('MemAvailable'))/1024 if value('MemTotal') else None,'compat_pss_mib':sum(map(int,re.findall(r'^Pss:\s+(\d+)',b,re.M)))/1024,'compat_processes':len(re.findall('M11_PROCESS pid=',b)),'winewayland': 'M11_WINE_WAYLAND_MAPPED' in b,'cpu_ticks':list(map(int,cpu[1].split())) if cpu else None})
for i in range(2,len(rows)):
 a,b=rows[i-1:i+1];x=a['cpu_ticks'];y=b['cpu_ticks'];delta=[v-u for u,v in zip(x,y)];total=sum(delta[:8]);b['interval_cpu_percent']=100*(total-delta[3]-delta[4])/total if total else None
 b['process_cpu_percent']={}
 for pid,v in b['processes'].items():
  old=a['processes'].get(pid)
  if old and old['start']==v['start'] and total:b['process_cpu_percent'][pid]={'name':v['name'],'kind':v['kind'],'percent':100*(v['ticks']-old['ticks'])/total}
if len(rows)>=3:rows[2]['interval_idle_cpu_percent']=rows[2]['interval_cpu_percent']
quiet=[]
for b in s.split('M11_IDLE_CPU_BEGIN')[1:]:
 b=b.split('M11_IDLE_CPU_END')[0];values=re.findall(r'^cpu\s+([\d ]+)$',b,re.M);assert len(values)==2
 x,y=[list(map(int,v.split())) for v in values];d=[v-u for u,v in zip(x,y)];total=sum(d[:8]);quiet.append({'cpu_percent':100*(total-d[3]-d[4])/total,'cpu_ticks_before':x,'cpu_ticks_after':y,'uptimes':re.search(r'M11_IDLE_UPTIME before=(.*?) after=(.*)',b)[0]})
print(json.dumps({'source':str(p),'quiet_cpu_windows':quiet,'samples':rows,'scope':'observations only; final gates require completed workflow and independent disk audit'},indent=2))
