#!/usr/bin/env python3
import argparse,shutil
from pathlib import Path
from test_desktop import REPO,run
p=argparse.ArgumentParser();p.add_argument('output',type=Path);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
with (a.output/'suite.started').open('x') as f:f.write('M6 fresh sequential cohort\n')
for arch in ['amd64','arm64']:
 image=REPO/f'build/m6-verified-{arch}'
 for n in ['SHA256SUMS','packages.tsv','build.env','BINARIES.sha256','source-inputs.sha256','image-audit.json','filesystem-header.txt','libraries.txt']:
  shutil.copyfile(image/n,a.output/(f'{arch}-'+('image-SHA256SUMS' if n=='SHA256SUMS' else n)))
 run(arch,image,a.output/'ordinary','ordinary',True)
 run(arch,image,a.output/'warmup','warmup')
for i in [1,2,3]:
 for arch in ['amd64','arm64']:run(arch,REPO/f'build/m6-verified-{arch}',a.output,f'run{i}')
print('M6_SUITE_PASS measured_boots=6 excluded_warmups=2 ordinary_boots=2',flush=True)
