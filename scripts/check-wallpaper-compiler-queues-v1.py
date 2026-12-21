#!/usr/bin/env python3
from pathlib import Path
import sys,json,subprocess
assert sys.platform=='linux' and Path('/var/tmp/zuno-compiler.m4-arm64').is_dir()
E=Path('evidence/m15.1-wallpaper-library-v1');rows=[]
for p in sorted(Path('/sys/block').glob('loop*/queue/wbt_lat_usec')):
 value=p.read_text().strip();assert value=='2000',(str(p),value)
 b=p.parent.parent/'loop/backing_file';rows.append({'queue':str(p),'wbt_lat_usec':value,'backing':b.read_text().strip() if b.exists() else None})
assert rows
if '--baseline' in sys.argv:
 target=E/'compiler-loop-default-baseline.json';assert not target.exists();target.write_text(json.dumps({'scope':'compiler VM only; no settings changed','queues':rows},indent=2)+'\n')
else:
 assert not subprocess.check_output(['losetup','-a'],text=True).strip(),'audit loops still attached'
 assert all(x['backing'] is None for x in rows)
 (E/'compiler-loop-final.json').write_text(json.dumps({'result':'unchanged defaults verified','M14_changed_queue_settings':False,'scope':'compiler VM only; no target OS or physical disk tuning','queues':rows},indent=2)+'\n')
print('M14_COMPILER_QUEUE_DEFAULTS_VERIFIED')
