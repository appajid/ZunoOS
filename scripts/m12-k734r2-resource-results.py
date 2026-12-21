#!/usr/bin/env python3
from pathlib import Path
import sys,re,json,statistics
arch=sys.argv[1];E=Path('evidence/m12-k734r2')
def parse(name):
 s=(E/f'{arch}-{name}.serial.log').read_text(errors='replace');mem=[];total=None
 for l in s.splitlines():
  m=re.search(r'MemTotal:\s+(\d+) kB',l)
  if m:total=int(m[1])
  m=re.search(r'MemAvailable:\s+(\d+) kB',l)
  if m and total:mem.append((total-int(m[1]))/1024)
 cpu=[]
 for l in s.splitlines():
  m=re.search(r'\bcpu\s+((?:\d+\s+){3,}\d+)',l)
  if m:cpu.append(list(map(int,m[1].split())))
 busy=[]
 for a,b in zip(cpu[::2],cpu[1::2]):
  delta=[y-x for x,y in zip(a[:8],b[:8])];n=sum(delta);assert n>0;busy.append((n-delta[3]-delta[4])*100/n)
 return mem,busy
control,_=parse('control');used,cpu=parse('user');assert len(control)==3 and len(used)==3 and len(cpu)==6
r={'arch':arch,'native_ab_control_ram_mib':control,'control_median_mib':statistics.median(control),'m12_settled_ram_mib':used,'m12_median_mib':statistics.median(used),'delta_mib':statistics.median(used)-statistics.median(control),'quiet_idle_cpu_percent':cpu,'configured_guest_ram_mib':1024,'settle_after_health_seconds':60,'scope':'QEMU native-only M10 A/B control versus M12 with same CPU/RAM/display; test-agent differences and external HD2 I/O noted; not physical speed/minimum RAM claims'}
assert r['delta_mib']<=32 and max(cpu)<=3,r
(E/f'{arch}-resource-results.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r,indent=2))
