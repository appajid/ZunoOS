#!/usr/bin/env python3
"""One sequential cohort; excluded warmups, three normal boots, one fault each."""
import argparse
from pathlib import Path
from test_graphics import REPO, run

parser=argparse.ArgumentParser()
parser.add_argument('output',type=Path)
args=parser.parse_args()
args.output.mkdir(parents=True,exist_ok=True)
with (args.output/'suite.started').open('x') as f: f.write('Fresh cohort; never overwrite or append runs.\n')
for arch in ['amd64','arm64']:
    run(arch,REPO/f'build/m3-verified-{arch}',args.output/'warmup','warmup')
for index,logout in enumerate(['pointer','escape','tab-enter'],1):
    for arch in ['amd64','arm64']:
        run(arch,REPO/f'build/m3-verified-{arch}',args.output,f'run{index}',logout=logout)
for arch in ['amd64','arm64']:
    run(arch,REPO/f'build/m3-verified-{arch}',args.output,'fault',fault=True)
print('M3_SUITE_PASS normal_boots=6 failure_cleanup_boots=2 excluded_warmups=2',flush=True)
