from pathlib import Path
import os,sys,subprocess,time,json,hashlib,shutil
arch=sys.argv[1];sdk=Path('/var/tmp/zuno-compiler.m4-'+arch);E=Path('evidence/m15.1-input-menu-v1');src='src-m151-input-menu-v4';out='out-m151-input-menu-v4'
shutil.copyfile('tests/m151-input-menu/bridge.cpp',sdk/src/'bridge.cpp')
subprocess.run(['chroot',str(sdk),'sh','-c',f'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/{src}/hardware-native /{src}/bridge.cpp /{src}/hardware-native/desktop.cpp /{src}/hardware-native/notifications.cpp -o /{out}/bridge-test $(pkg-config --cflags --libs cairo libjpeg pangocairo dbus-1)'],check=True)
paths=[sdk/'run/zuno',sdk/'run/zuno-bus-test',sdk/'var/lib/zuno-user'];assert all(not p.exists() for p in paths)
for p in paths:p.mkdir(mode=0o700 if p.name!='zuno-bus-test' else 0o750);os.chown(p,996,988)
policy=Path('config/input/session-bus-menu-v1.conf').read_text();derived=policy.replace('/run/zuno-bus/bus','/run/zuno-bus-test/bus').replace('user="zuno-app"','user="993"').replace('user="zuno"','user="996"').replace('user="root"','user="0"');config=sdk/'tmp/zuno-input-menu-bus.conf';config.write_text(derived)
env={'PATH':'/usr/bin:/bin','HOME':'/tmp','DBUS_SESSION_BUS_ADDRESS':'unix:path=/run/zuno-bus-test/bus'};processes=[];logs=[]
def run_uid(args,uid,**kwargs):
 def child():os.chroot(sdk);os.chdir('/');os.setgroups([]);os.setgid(988);os.setuid(uid)
 return subprocess.Popen(args,preexec_fn=child,env=env,**kwargs)
def probe(mode,uid=993):
 with (E/f'{arch}-r4-bus-{mode}-{uid}.log').open('xb') as log:
  p=run_uid([f'/{out}/bridge-test',mode],uid,stdout=log,stderr=log);assert p.wait(timeout=40)==0,(mode,uid)
try:
 log=(E/f'{arch}-r4-bus-daemon.log').open('xb');logs.append(log);daemon=run_uid(['/usr/bin/dbus-daemon','--nofork','--nopidfile','--config-file=/tmp/zuno-input-menu-bus.conf'],996,stdout=log,stderr=log);processes.append(daemon)
 deadline=time.monotonic()+20
 while not (sdk/'run/zuno-bus-test/bus').exists():assert daemon.poll() is None and time.monotonic()<deadline;time.sleep(.05)
 log=(E/f'{arch}-r4-bus-server.log').open('xb');logs.append(log);server=run_uid([f'/{out}/bridge-test','server'],996,stdin=subprocess.PIPE,stdout=log,stderr=log);processes.append(server)
 time.sleep(1);assert server.poll() is None
 probe('probe');probe('deny',0);server.stdin.write(b'L');server.stdin.flush();time.sleep(.3);probe('locked');server.stdin.write(b'U');server.stdin.flush();time.sleep(.3);probe('get');server.stdin.write(b'Q');server.stdin.flush();assert server.wait(timeout=15)==0
 result={'result':'verified','app_uid':993,'server_uid':996,'owner_name_refusal':True,'root_peer_bus_refusal':True,'unknown_method_interface_refused':True,'wrong_path_signature_id_refused':True,'one_pending_and_rate_limit':True,'locked_refusal_unlocked_recovery':True,'SettingsClient_Get_Select_and_direct_open':True,'backend':'fixed-protocol test double; real unchanged compositor module separately verified and target-QEMU tested','production_policy_sha256':hashlib.sha256(policy.encode()).hexdigest(),'numeric_identity_test_policy_sha256':hashlib.sha256(derived.encode()).hexdigest(),'numeric_identity_mapping':'SDK policies replace names only: zuno=996, zuno-app=993, root=0; target mapping independently attested'}
 (E/f'{arch}-r4-bus-policy.json').write_text(json.dumps(result,indent=2)+'\n');print('COMPACT_INPUT_BUS_POLICY_PASS',arch)
finally:
 for p in reversed(processes):
  if p.poll() is None:p.terminate();p.wait(timeout=10)
 for f in logs:f.close()
 # Only these newly created test fixture directories are removed.
 for p in paths:shutil.rmtree(p)
