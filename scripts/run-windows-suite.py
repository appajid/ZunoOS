#!/usr/bin/env python3
import argparse,shutil
from pathlib import Path
from test_windows import REPO,run
from test_desktop import run as desktop
p=argparse.ArgumentParser();p.add_argument('output',type=Path);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
with (a.output/'suite.started').open('x') as f:f.write('M7 fresh sequential cohort; three independent prefixes\n')
im=REPO/'build/m7-verified-amd64'
for name in ['SHA256SUMS','base-SHA256SUMS','base-packages.tsv','packages.tsv','package-sizes.tsv','build.env','source-inputs.sha256','image-audit.json','account-status.txt','filesystem-header.txt','wine-version.txt']:
 shutil.copyfile(im/name,a.output/('image-SHA256SUMS' if name=='SHA256SUMS' else name))
desktop('amd64',im,a.output/'ordinary','ordinary',True)
for i in [1,2,3]:run(im,a.output,f'run{i}')
print('M7_SUITE_PASS measured_boots=3 ordinary_desktop_boots=1',flush=True)
