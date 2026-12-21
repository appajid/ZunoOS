from pathlib import Path
import json,re,hashlib,statistics
E=Path('evidence/a2.3-r1');out={'result':'verified runtime and resource checks only; final artifact/state acceptance separate','cases':{},'resources':{}}
markers=['A22_PRELOGIN_DENIED','A22_ACCOUNT_LOCKED','A22_ACCOUNT_EXPIRED','A22_ACCOUNT_ORIGINAL_RESTORED','A22_DUPLICATE_REFUSED','A22_LOCK_OWNER_UNCHANGED','A22_APP_CHILD pid=','A22_OLD_BUS_CLOSED','A22_OLD_PORTAL_CLOSED','A22_STALE_PLATFORM_EPOCH_REFUSED_WITHOUT_MUTATION','A22_OLD_PROCESSES_AND_CONNECTIONS_CLEARED','A22_FRESH_GENERATION','A22_PORTAL_GENERATION_REFUSED','A22_APP_KILLED','A22_LAUNCHER_KILLED','A22_OWNER_KILLED','A22_COMPOSITOR_RESTART_REQUESTED','A22_CLEANUP_FAULT_ARMED','A22_FAILED_CLEANUP_REFUSES_ADMISSION','A22_RECOVERY_REQUESTED']
for a in ['arm64','amd64']:
 for mode in ['normal','cold','diagnostic']:
  where=E if mode=='diagnostic' else Path('evidence/a2.3-r1');tag=a+'-'+mode;report=json.loads((where/(tag+'-runtime.json')).read_text());log=where/(tag+'.serial.log');text=log.read_text(errors='replace');actual='\n'.join(l for l in text.splitlines() if 'agent.sh[' not in l)
  assert report['result']=='verified' and report['serial_sha256']==hashlib.sha256(log.read_bytes()).hexdigest()
  source=Path('scripts/run-a23-r1.py');assert report['controller_sha256']==hashlib.sha256(source.read_bytes()).hexdigest()
  assert 'reboot: Power down' in actual and 'ZUNO_A22 CLEANUP_DELEGATED_SHUTDOWN' in actual and 'ZUNO_A22 CLEANUP_COMPLETE' in actual
  for bad in ['BUG:','status=11/SEGV','Segmentation fault','A22_AGENT_FAILURE=','ZUNO_A22 ACTIVATION_WITHOUT_MAIN_SURFACE']:assert bad not in text,(tag,bad)
  assert re.search(r'ZUNO_M5 FILE_READ opened=\d+ bytes=\d+ readonly=1 fd_closed=1',actual)
  assert actual.count('ZUNO_M8 AUTH_DENIED')>=2
  if mode=='diagnostic':
   for m in markers:assert m in text,(tag,m)
   assert text.count('A22_RESET_IS_CLOSED')==3
   failed=text.index('A22_CLEANUP_FAULT_ARMED');recovered=text.index('A22_RECOVERY_REQUESTED');assert failed<text.index('ZUNO_A22 CLEANUP_FAILED')<recovered
   position=0
   for line in text.splitlines(keepends=True):
    if 'agent.sh[' not in line and 'ZUNO_A2 SESSION_END clean=0' in line:assert failed<position<recovered
    position+=len(line)
  else:
   assert 'A22_AGENT_READY' not in text and 'M147_DIAGNOSTIC_TOOLS' not in text and 'ZUNO_A2 SESSION_END clean=0' not in actual and 'CLEANUP_FAILED' not in actual
   if mode=='normal':
    assert actual.count('ZUNO_M8 SESSION_LOGOUT')==4
    assert actual.count('ZUNO_A22 SESSION_ADMITTED generation=')==5
    assert actual.count('ZUNO_M8 LOGIN_ACTIVE')==9
    assert actual.count('ZUNO_M5 FILE_READ opened=')==4
   if mode=='cold':assert 'ZUNO_M110 DOCUMENT_OPEN bytes=16' in actual
  out['cases'][tag]={'result':'verified','evidence':str(where/(tag+'-runtime.json')),'image':str(Path('build/a23-r1-'+a)/('diagnostic.img' if mode=='diagnostic' else 'normal.img')),'controller':str(source),'serial_sha256':report['serial_sha256']}
 s=(E/(a+'-diagnostic.serial.log')).read_text(errors='replace');pss=[int(v) for v in re.findall(r'A22_OWNER_PSS_KIB (\d+)',s)];ticks=[int(v) for v in re.findall(r'A22_OWNER_CPU_TICKS (\d+)',s)];ram=[int(v) for v in re.findall(r'A22_SYSTEM_USED_KIB (\d+)',s)];cpu=[float(v) for v in re.findall(r'A22_SYSTEM_QUIET_CPU_PERCENT ([\d.]+)',s)]
 assert len(pss)==3 and len(ticks)==2 and len(ram)==3 and len(cpu)==1 and max(pss)<=12288 and ticks[1]==ticks[0]
 out['resources'][a]={'owner_pss_kib':pss,'owner_pss_median_kib':statistics.median(pss),'owner_idle_cpu_tick_samples':ticks,'owner_idle_cpu_delta':ticks[1]-ticks[0],'system_used_kib':ram,'system_used_median_mib':statistics.median(ram)/1024,'quiet_cpu_percent':cpu[0],'system_memory_definition':'MemTotal-MemAvailable','scene':'Home active, Settings restored in background after read-only document grant, authenticated owner; diagnostic observer; 1024 MiB/2 vCPU/no NIC on HD2; no competing target VM','quiet_cpu_definition':'three-second aggregate busy excluding idle+iowait; no boot-speed or hardware comparison'}
(E/'runtime-matrix.json').write_text(json.dumps(out,indent=2)+'\n');print('A23_ALL_SIX_RUNTIME_AND_RESOURCE_GATES_PASS')
