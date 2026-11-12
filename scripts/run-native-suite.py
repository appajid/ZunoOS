#!/usr/bin/env python3
import argparse,shutil
from pathlib import Path
from test_native import REPO,run
from smoke_native import run as smoke
p=argparse.ArgumentParser();p.add_argument('output',type=Path);a=p.parse_args()
a.output.mkdir(parents=True,exist_ok=True)
with (a.output/'suite.started').open('x') as f:f.write('M4 fresh sequential cohort\n')
for arch in ['amd64','arm64']:
    image=REPO/f'build/m4-verified-{arch}'
    for name in ['SHA256SUMS','packages.tsv','build.env','BINARIES.sha256','source-inputs.sha256','image-audit.json','filesystem-header.txt','libraries.txt']:
        target=f'{arch}-'+('image-SHA256SUMS' if name=='SHA256SUMS' else name)
        shutil.copyfile(image/name,a.output/target)
    smoke(arch,image,a.output/'ordinary')
    run(arch,image,a.output/'warmup','warmup')
for i,logout in enumerate(['pointer','escape','tab-enter'],1):
    for arch in ['amd64','arm64']:run(arch,REPO/f'build/m4-verified-{arch}',a.output,f'run{i}',logout)
print('M4_SUITE_PASS measured_boots=6 excluded_warmups=2 ordinary_boots=2',flush=True)
