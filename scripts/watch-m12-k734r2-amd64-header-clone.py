#!/usr/bin/env python3
from pathlib import Path
import subprocess,time,json
E=Path('evidence/m12-k734r2');deadline=time.monotonic()+10800
# ARM clone and destructive-header recovery already passed. Only extend the
# wait for the as-yet-uninstalled x86 target; never clone/retest the ARM artifact.
assert (E/'arm64-header-recovery.exit').read_text().strip()=='0'
while not (E/'amd64-installation.json').exists():
 assert time.monotonic()<deadline;time.sleep(2)
D=Path('build/m12-k734r2-amd64');p=D/'header-recovery.img';ready=E/'amd64-header-clone.ready';assert not p.exists() and not ready.exists()
subprocess.run(['cp','-c',str(D/'installed.img'),str(p)],check=True);p.chmod(0o600);ready.write_text('ready\n')
(E/'header-clone-wait-extension.json').write_text(json.dumps({'scope':'x86 TCG/external-drive host orchestration only','arm64_previous_recovery_preserved':True,'amd64_clone_created_after_successful_install':True,'wait_limit_seconds':10800},indent=2)+'\n')
print('M12_AMD64_HEADER_CLONE_READY',flush=True)
