#!/usr/bin/env python3
import argparse
from pathlib import Path
from test_window_buttons import run,REPO
p=argparse.ArgumentParser();p.add_argument('evidence',type=Path);a=p.parse_args()
for arch in ['amd64','arm64']:run(arch,REPO/f'build/m6-verified-{arch}',a.evidence/'window-buttons')
print('M6_POINTER_CONTROLS_PASS both_architectures',flush=True)
