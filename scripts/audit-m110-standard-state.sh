#!/bin/sh
set -eu
arch=$1;out=build/m10.10-a11y-standard-$arch;image=$(readlink -f "$out/standard-audit.img")
L=$(losetup --find --show --partscan --read-only "$image");p=$L;[ "$arch" != amd64 ] || p=${L}p1
r=$(mktemp -d);trap 'mountpoint -q "$r" && umount "$r" || :;losetup -d "$L";rmdir "$r"' EXIT
e2fsck -fn "$p";mount -o ro,noload "$p" "$r"
python3 scripts/m103-user-tree.py "$r/var/lib/zuno-user" "$out/standard-user-audit.json"
python3 - "$r" "$arch" <<'PY'
from pathlib import Path
import sys,json,hashlib,shutil,re,statistics,subprocess
root=Path(sys.argv[1]);a=sys.argv[2];ev=Path('evidence/m10-release')
# Resolve systemd's effective Group, including the retained M5 app.conf override.
passwd=[x.split(':') for x in (root/'etc/passwd').read_text().splitlines() if x.startswith('zuno:')];assert len(passwd)==1 and int(passwd[0][2])==996
unit=(root/'etc/systemd/system/zuno-session.service').read_text();assert re.search(r'^StateDirectory=zuno-user$',unit,re.M)
fragments=[root/'etc/systemd/system/zuno-session.service',*sorted((root/'etc/systemd/system/zuno-session.service.d').glob('*.conf'))]
groups=[]
for f in fragments:groups.extend(re.findall(r'^Group=(.+)$',f.read_text(),re.M))
assert groups[-1]=='zuno-app'
entry=[x.split(':') for x in (root/'etc/group').read_text().splitlines() if x.startswith('zuno-app:')];assert len(entry)==1
service_gid=int(entry[0][2]);assert service_gid==988
before=json.loads(Path(f'build/m10.10-a11y-standard-{a}/user-before.json').read_text());after=json.loads(Path(f'build/m10.10-a11y-standard-{a}/standard-user-audit.json').read_text());assert before.keys()==after.keys()
adjusted=0
for name,old in before.items():
 new=after[name];assert {k:v for k,v in old.items() if k!='gid'}=={k:v for k,v in new.items() if k!='gid'}
 assert new['gid']==service_gid and old['gid'] in [996,service_gid]
 assert new['uid']==996 and new['mode']==(448 if name=='.' else 384)
 if old['gid']!=new['gid']:adjusted+=1
# A member of the configured shared app group must still be unable to read notes.
denied=subprocess.run(['chroot',str(root),'runuser','-u','zuno-app','--','/usr/bin/test','-r','/var/lib/zuno-user/entry-000.txt'])
assert denied.returncode==1
for name in ['session-bus.conf','accessibility-bus.conf']:assert (root/'etc/zunoos'/name).read_bytes()==(ev/'frozen-config'/name).read_bytes()
for name in ['zuno-shell','zuno-picker','libzuno-accessibility.so','zuno-accessibility-broker']:
 source='zuno-settings' if name in ['zuno-shell','zuno-picker'] else name
 assert (root/'usr/lib/zunoos'/name).read_bytes()==Path(f'build/m10.10-final-{a}/{source}').read_bytes()
assert (root/'usr/lib/zunoos/m110-test-agent').read_text()==Path('tests/m10.10/agent.sh').read_text().replace(' AT_SPI_BUS_ADDRESS=unix:path=/run/zuno-a11y/bus','')
logs=list((root/'var/log/zuno-hardware').glob('*-boot-*.log'));assert len(logs)==1
out=ev/f'{a}-standard-saved-bootlogs';out.mkdir(exist_ok=True)
t=logs[0].read_text();assert not t.split('\nFAILED_UNITS\n',1)[1].split('\nKERNEL_LOG\n',1)[0].strip()
shutil.copyfile(logs[0],out/logs[0].name);samples=[];stats=[];uptimes=[]
for part in t.split('M8_IDLE_SAMPLE=')[1:]:
 v={k:int(n) for k,n in re.findall(r'\b(MemTotal|MemAvailable):\s+(\d+)',part)};samples.append((v['MemTotal']-v['MemAvailable'])/1024);uptimes.append(float(re.search(r'uptime=([0-9.]+)',part)[1]));stats.append([int(x) for x in re.search(r'^cpu\s+([\d ]+)$',part,re.M)[1].split()[:8]])
assert len(samples)==3;cpu=[]
for x,y in zip(stats,stats[1:]):
 d=[b-a for a,b in zip(x,y)];cpu.append(100*(sum(d)-d[3]-d[4])/sum(d))
serial=(ev/f'{a}-a11y-standard-final.log').read_text();ready=re.search(r'^\[\s*([0-9.]+)\].*Successfully activated service .org.a11y.Bus',serial,re.M);assert ready and min(uptimes)>float(ready[1]),'broker must exist before all idle samples'
pss=[]
for part in serial.split('M110_RESIDENT name=')[1:]:
 name=part.split()[0];m=re.search(r'\bPss:\s+(\d+) kB',part);assert m;pss.append({'name':name,'mib':int(m[1])/1024})
broker=[x['mib'] for x in pss if x['name'].startswith('zuno-accessibil')];assert len(broker)==1 and broker[0]<=6
base=json.loads(Path('evidence/m10.8/verified-results.json').read_text())['results'][a]['idle_ram_median_mib'];assert statistics.median(samples)-base<=32 and max(cpu)<=3
result={'result':'verified','arch':a,'personal_contents_uid_modes_unchanged':True,'first_boot_group_normalization':{'entries':adjusted,'from_gid':996,'to_service_gid':service_gid,'account_primary_gid':int(passwd[0][3]),'policy':'StateDirectory=zuno-user; retained app.conf Group=zuno-app; private 0700/0600 modes still deny app reads'},'core_payload_identical_to_canonical':True,'only_test_observer_address_override_removed':True,'idle_ram_mib':samples,'idle_ram_median_mib':statistics.median(samples),'m108_median_mib':base,'idle_ram_delta_mib':statistics.median(samples)-base,'idle_cpu_percent':cpu,'broker_before_sample_s':float(ready[1]),'sample_uptimes_s':uptimes,'resident_pss':pss,'broker_pss_mib':broker[0],'physical_arm64':'pending'}
(ev/f'{a}-standard-state-audit.json').write_text(json.dumps(result,indent=2)+'\n');print('M110_STANDARD_STATE_AND_IDLE_VERIFIED',a)
PY
