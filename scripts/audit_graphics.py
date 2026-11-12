#!/usr/bin/env python3
"""Re-derive the accepted M3 cohort from final logs and scanout pixels."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import shutil
import statistics
import struct
import tempfile
import zlib
from test_graphics import validate, REPO


def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()


def scanout_pixels(path):
    data=path.read_bytes()
    if data[:8]!=b'\x89PNG\r\n\x1a\n': raise ValueError('invalid PNG')
    position=8; compressed=b''; dimensions=None; ended=False
    while position<len(data):
        length=struct.unpack_from('>I',data,position)[0]
        kind=data[position+4:position+8]; payload=data[position+8:position+8+length]
        crc=struct.unpack_from('>I',data,position+8+length)[0]
        if zlib.crc32(kind+payload)&0xffffffff!=crc: raise ValueError('PNG CRC mismatch')
        if kind==b'IHDR': dimensions=struct.unpack('>IIBBBBB',payload)
        elif kind==b'IDAT': compressed+=payload
        elif kind==b'IEND': ended=True
        position+=12+length
    if not ended or dimensions!=(1024,768,8,2,0,0,0): raise ValueError('unexpected scanout format')
    rows=zlib.decompress(compressed); stride=1024*3+1
    if len(rows)!=stride*768 or any(rows[i*stride]!=0 for i in range(768)): raise ValueError('unexpected PNG rows')
    pixels=b''.join(rows[i*stride+1:(i+1)*stride] for i in range(768))
    return pixels


def scanout_hash(path): return hashlib.sha256(scanout_pixels(path)).hexdigest()


def check(evidence):
    expected={f'{a}-{label}.json' for a in ['amd64','arm64'] for label in ['run1','run2','run3','fault']}
    files={p.name for p in evidence.glob('*.json') if p.name.startswith(('amd64-run','arm64-run','amd64-fault','arm64-fault'))}
    if files!=expected: raise ValueError('need exactly six measured boots and two failure boots')
    records=[]
    for name in sorted(expected):
        row=json.loads((evidence/name).read_text()); stem=(evidence/name).with_suffix('')
        fault=name.endswith('-fault.json')
        arch=name.split('-')[0]
        if row['arch']!=arch or row['fault']!=fault: raise ValueError('record identity mismatch')
        serial=stem.with_suffix('.serial.log')
        if row['serial_sha256']!=digest(serial): raise ValueError('final serial hash mismatch')
        raw=serial.read_text()
        checked=validate(raw,arch,fault)
        if any(row[k]!=v for k,v in checked.items()): raise ValueError('record differs from raw evidence')
        if row['runner_sha256']!=digest(REPO/'scripts/test_graphics.py'): raise ValueError('runner source drift')
        if row['image_manifest_sha256']!=digest(evidence/f'{arch}-image-SHA256SUMS'): raise ValueError('wrong image manifest')
        if not fault:
            if row['logout_source']!={'pointer':'pointer','escape':'escape','tab-enter':'enter'}[row['logout']]: raise ValueError('wrong logout source')
            if set(row['screenshots'])!={'before','after'}: raise ValueError('missing scanout evidence')
            for stage,checksum in row['screenshots'].items():
                if scanout_hash(evidence/f'{stem.name}-{stage}.png')!=checksum: raise ValueError('scanout pixels mismatch')
            if row['screenshots']['before']==row['screenshots']['after']: raise ValueError('no visible change')
            # This card-background pixel is clear of text and both cursor positions.
            # A moved cursor alone cannot satisfy visible control-state acceptance.
            offset=(320*1024+64)*3
            before=scanout_pixels(evidence/f'{stem.name}-before.png')[offset:offset+3]
            after=scanout_pixels(evidence/f'{stem.name}-after.png')[offset:offset+3]
            if not (before[0]-after[0]>=25 and abs(before[1]-after[1])<=2 and abs(before[2]-after[2])<=2):
                raise ValueError('visible card state did not change')
        elif row['screenshots']: raise ValueError('failure scenario unexpectedly injected UI actions')
        records.append(row)
    normal=[r for r in records if not r['fault']]
    for arch in ['amd64','arm64']:
        subset=[r for r in normal if r['arch']==arch]
        if {r['logout'] for r in subset}!={'pointer','escape','tab-enter'}: raise ValueError('logout modes incomplete')
    summary={}
    for arch in ['amd64','arm64']:
        subset=[r for r in normal if r['arch']==arch]
        summary[arch]={}
        for metric in ['frame_seconds','host_frame_seconds','idle_memory_mib','warm_idle_memory_mib',
                       'configured_minus_available_mib','guest_idle_percent','warm_guest_idle_percent','pss_mib']:
            values=[r[metric] for r in subset]
            summary[arch][metric]=dict(median=statistics.median(values),min=min(values),max=max(values))
    return records,summary


def main():
    parser=argparse.ArgumentParser(); parser.add_argument('evidence',type=Path)
    parser.add_argument('--self-test',action='store_true'); args=parser.parse_args()
    records,summary=check(args.evidence)
    tampered=False; broken_png=False
    if args.self_test:
        with tempfile.TemporaryDirectory(prefix='zuno-m3-audit-') as tmp:
            copied=Path(tmp)/'evidence'; shutil.copytree(args.evidence,copied)
            path=copied/'arm64-run1.json'; original=path.read_bytes()
            altered=json.loads(original); altered['idle_memory_mib']+=1; path.write_text(json.dumps(altered))
            try: check(copied)
            except ValueError: tampered=True
            if not tampered: raise AssertionError('tampered record accepted')
            path.write_bytes(original)
            png=copied/'arm64-run1-before.png'; content=bytearray(png.read_bytes()); content[-5]^=1; png.write_bytes(content)
            try: check(copied)
            except ValueError: broken_png=True
            if not broken_png: raise AssertionError('corrupt scanout accepted')
    (args.evidence/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    normal=[r for r in records if not r['fault']]
    fields=['arch','label','logout','frame_seconds','host_frame_seconds','idle_memory_mib','warm_idle_memory_mib','pss_mib','guest_idle_percent','warm_guest_idle_percent','surface_draws']
    with (args.evidence/'runs.csv').open('w') as f:
        writer=csv.DictWriter(f,fieldnames=fields); writer.writeheader(); writer.writerows({k:r[k] for k in fields} for r in normal)
    audit=dict(measured_boots=6,failure_cleanup_boots=2,normal_ram_snapshots=36,
               failure_boot_ram_snapshots=6,scanouts_verified=12,visible_control_pairs_verified=6,verified_input_actions=126,
               logout_modes_per_architecture=3,tampered_record_rejected=tampered,corrupt_png_rejected=broken_png)
    (args.evidence/'audit.json').write_text(json.dumps(audit,indent=2)+'\n')
    print(json.dumps(dict(audit=audit,summary=summary),indent=2))


if __name__=='__main__': main()
