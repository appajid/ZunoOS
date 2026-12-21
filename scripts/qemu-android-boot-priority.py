"""Temporarily favor Android's UI threads during cold startup on the QEMU desktop."""
import json
import os
from pathlib import Path
import time

background = {b'WebViewLoader-x86', b'WebViewLoader-x86_64', b'com.android.smspush',
              b'com.android.printspooler', b'com.android.deskclock', b'com.android.localtransport'}
foreground = {b'com.android.systemui', b'com.android.settings', b'com.farmerbb.notepad', b'surfaceflinger'}
ui_threads = {'android.display', 'android.anim', 'android.ui', 'ActivityManager', 'RenderThread'}
output = Path('/run/zuno-boot-priority.json')

def identity(tid):
    # Start time excludes recycled thread IDs from restoration.
    fields=Path(f'/proc/{tid}/stat').read_text().rsplit(')',1)[1].split()
    return fields[19]

def main():
    deadline=time.monotonic()+210
    restore={}
    counts={}
    restored=0
    try:
        while time.monotonic()<deadline:
            for process in Path('/proc').iterdir():
                if not process.name.isdigit():
                    continue
                try:
                    name=(process/'cmdline').read_bytes().split(b'\0',1)[0]
                    name=name.rsplit(b'/',1)[-1]
                    if name not in foreground|background and name!=b'system_server':
                        continue
                    if name==b'com.farmerbb.notepad':
                        deadline=min(deadline,time.monotonic()+3)
                    for thread in (process/'task').iterdir():
                        tid=int(thread.name)
                        if name not in background and thread.name!=process.name and (thread/'comm').read_text().strip() not in ui_threads:
                            continue
                        previous=os.getpriority(os.PRIO_PROCESS,tid)
                        target=max(previous,8) if name in background else min(previous,-4)
                        if previous==target or tid in restore:
                            continue
                        stamp=identity(tid)
                        os.setpriority(os.PRIO_PROCESS,tid,target)
                        restore[tid]=(stamp,previous,target)
                        counts[name.decode()]=counts.get(name.decode(),0)+1
                except (OSError,IndexError,ValueError):
                    continue
            time.sleep(.7)
    finally:
        for tid,(stamp,previous,target) in restore.items():
            try:
                if identity(tid)==stamp and os.getpriority(os.PRIO_PROCESS,tid)==target:
                    os.setpriority(os.PRIO_PROCESS,tid,previous)
                    restored+=1
            except (OSError,IndexError,ValueError):
                continue
        output.write_text(json.dumps(dict(changed_threads=counts,restored_live_threads=restored))+'\n')

if __name__=='__main__':
    main()
