from f14_common import scripts,need,read,save,sha,frozen,ordered,disk_check,pin,fm,support,rescue,source,baseline,editor_sha,exe
import f14_common as prev
from pathlib import Path
import tempfile, subprocess, json
bulk=prev.bulk.parent/'ZunoOS-f15-r1'
hd=prev.hd.parent/'f15-r1'
logs,disks=hd/'arm64',bulk/'arm64'
need(bulk.parent.is_mount() and hd.parents[2].is_mount() and not any(p.is_symlink() for p in (bulk,hd,logs,disks)),'mounts')
tempfile.tempdir=str(bulk)
start=prev.disks/'save-4.qcow2'
parent_sha='8c1ad6984fcac92946061d6f85bcf76307dc08538ba66aa3668282df3e0f8579'
roots=read(prev.hd/'build-3-preflight.json')['prepared']['roots']
note='92fb7534e1c9bbb7c41a9fb51e2367f364aad0a8fcebd9679c48422324b96553'
def check_base():
    need(sha(prev.hd/'SHA256SUMS')=='0699da8b86d85f5021161217119262bdadb037f3cd4b3cb3447ac648d2145a4e','F14 inventory')
    subprocess.run(['shasum','-a','256','--quiet','-c','SHA256SUMS'],cwd=prev.hd,check=True)
    need(roots['A']['partition_sha256']=='320e421767a8138b8328df32b9088a0675266857007e45852824cad9e1eed351','F14 A')
    frozen(start,parent_sha)
    need(disk_check(start,prev.disks/'install-4.qcow2')==parent_sha,'F14 parent')
    d=read(prev.hd/'verified.json')['readback']['check-2']
    need(d['npp-prefix/drive_c/work/note.txt']==note and d['prefix/drive_c/work/zuno.zip']==baseline['zip'],'F14 file evidence')
    need(sha(exe)==editor_sha,'installer')
    return dict(source=str(start),disk=parent_sha,roots=roots,note=note,zip=baseline['zip'],member=baseline['member'],runtime=pin,installer=editor_sha)
import re
steps=('remove','reinstall','cold')
choices=('keep','delete')
build='build-1'
def preview():
    p=bulk/build/'preview.qcow2'
    frozen(p,read(hd/build/'artifacts.json')['preview.qcow2']['sha256'])
    return p
def preview_roots():
    trace=(hd/build/'assembly.log').read_text(errors='replace')
    need('ASSEMBLY_OK' in trace and '12 passed' in trace,'build result')
    return dict(roots,A={'partition_sha256':re.search(r'([a-f0-9]{64})  /dev/vdb4',trace)[1]})
def selected_result(choice,step):
    # The first Keep cold capture showed the selected ZIP before its contents appeared.
    return logs/(choice+'-'+step+('-2' if (choice,step)==('keep','cold') else '-1'))/'result.json'
def last(choice,step):
    if step=='start':return preview()
    record=selected_result(choice,step)
    disk=disks/(record.parent.name+'.qcow2')
    frozen(disk,read(record)['disk'])
    return disk
