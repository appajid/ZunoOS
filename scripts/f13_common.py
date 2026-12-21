"""F13. Independent child disks of the last ordinary F12 cold boot."""
import json,subprocess,tempfile,sys
from pathlib import Path
import f12_common as prev
from f12_common import scripts,need,read,save,sha,frozen,ordered,disk_check,pin,fm,exe_pin,support,rescue,source,roots
bulk=prev.bulk.parent/'ZunoOS-f13-r1'
hd=prev.hd.parent/'f13-r1'
disks,logs=bulk/'arm64',hd/'arm64'
need(bulk.parent.is_mount() and hd.parents[2].is_mount() and not any(d.is_symlink() for d in (hd,bulk,logs,disks)),'storage')
tempfile.tempdir=str(bulk)
start=prev.disks/'cold-1.qcow2'
start_pin='5cb0a7959d7c6d1d3d93a2e6be43f39345f602acbab5b1918b9927b433649c62'
baseline=read(prev.logs/'create-1/result.json')
choices=('keep','delete')
steps=('remove','reinstall','cold')
def last(choice,step):
    if step=='start':
        frozen(start,start_pin)
        return start
    record,=logs.glob(f'{choice}-{step}-*/result.json')
    disk=disks/(record.parent.name+'.qcow2')
    frozen(disk,read(record)['disk'])
    return disk
def inputs():
    need(sha(prev.hd/'SHA256SUMS')=='b4aeb49ad5b2fba8230cc61d7c0bf0dcaf739772ef5504f6dfb03aab8daae7a7','F12 inventory')
    subprocess.run(['shasum','-a','256','--quiet','-c','SHA256SUMS'],cwd=prev.hd,check=True)
    origin=read(prev.logs/'source.json')
    need(origin==prev.verify(),'signed update + starting OS')
    parent=prev.start
    for stage in ('update','prepare','runtime','guided','create','cold'):
        disk,data=prev.last(stage)
        if stage=='create':
            fixture=prev.disks/'create-1-fixture.qcow2'
            need(disk_check(fixture,parent)==data['fixture'],'fixture')
            parent=fixture
        need(disk_check(disk,parent,stage=='update')==data['disk'],'F12 chain '+stage)
        parent=disk
    need(parent==start and data['disk']==start_pin,'starting point')
    need(baseline['zip']=='dc08beea4ba1a499f8fda6409a6a8bde04695968d669df968cdc8efd3897a899','saved archive')
    return dict(parent=str(start),disk=start_pin,zip=baseline['zip'],member=baseline['member'],runtime=pin,installer=exe_pin,app=fm,roots=roots,bundle=origin['bundle'])
if __name__=='__main__':
    disks.mkdir(parents=True)
    logs.mkdir(parents=True)
    save(logs/'source.json',inputs())
    print('F12 signed update, disk lineage and evidence validated')
