#!/usr/bin/env python3
"""Undo the recorded temporary compiler-VM loop queue setting only."""
import json,sys,re
from pathlib import Path
assert sys.platform=='linux' and Path('/var/tmp/zuno-compiler.m4-arm64').is_dir() and Path('/var/tmp/zuno-compiler.m4-amd64').is_dir()
p=Path('evidence/m10-release/compiler-loop-io-tuning.json');source=json.loads(p.read_text());rows=[]
for old in source['queues']:
 q=Path(old['queue']);assert re.fullmatch(r'/sys/block/loop\d+/queue/wbt_lat_usec',str(q)) and old['before']=='2000'
 if not q.exists():rows.append({'queue':str(q),'status':'queue not present after detach'});continue
 backing=q.parent.parent/'loop/backing_file';now=backing.read_text().strip() if backing.exists() else None;previous=q.read_text().strip();q.write_text(old['before']);assert q.read_text().strip()==old['before']
 rows.append({'queue':str(q),'current_backing':now,'observed_before_restore':previous,'restored':old['before']})
Path('evidence/m10-release/compiler-loop-io-restored.json').write_text(json.dumps({'result':'restored','scope':'retained compiler VM loop queues only; no target OS or physical disk setting','queues':rows},indent=2)+'\n');print('M110_COMPILER_QUEUE_SETTINGS_RESTORED')
