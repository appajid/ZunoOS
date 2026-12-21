"""Test a clean Android installation and reopen the saved note on a separate boot."""
import argparse
from pathlib import Path
import re
import runpy

scripts = Path(__file__).resolve().parent
candidate = runpy.run_path(str(scripts/'android-installer-candidate.py'))
fresh = runpy.run_path(str(scripts/'check-1315-android.py'))
require, reports, version = (candidate[k] for k in ('require','reports','version'))


def verify(arch, label, cold):
    data = (reports/arch/label/'boot.log').read_text(errors='replace')
    fault = re.search(r'Kernel panic|Oops:|WARNING: CPU|\] BUG:|watchdog:.*lockup|general protection fault|'
                      r'Unable to handle kernel|rcu:.*stall|blocked for more than|oom-kill|out of memory|'
                      r'ZUNO_APK_(INSTALL_UNCONFIRMED|VERIFY_FAILED)',data,re.I)
    require(not fault, f'Boot or installer error in {arch}/{label}: {fault}')
    require('debug-shell.service' not in data and 'ZUNO_GUIDED APK_ICON' in data
            and data.count('ZUNO_ANDROID_TABLET')==1,'Expected one ordinary launcher session')
    count = 0 if cold else 1
    require(data.count('ZUNO_APK_INSTALL_REQUEST') == data.count('ZUNO_APK_INSTALL_RETURN') ==
            data.count('ZUNO_APK_INSTALLED') == count,'Unexpected number of install operations')
    if not cold:
        require(0 < data.index('ZUNO_APK_INSTALL_REQUEST') < data.index('ZUNO_APK_INSTALL_RETURN rc=0') <
                data.index('ZUNO_APK_INSTALLED'),'Android package manager response')
    return fresh['check_boot'](reports/arch/label/'boot.log', arch, not cold, version)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arch',choices=['amd64','arm64'])
    parser.add_argument('label',choices=['primary','repeat'])
    parser.add_argument('--cold-only',action='store_true')
    args = parser.parse_args()
    before = set((reports/args.arch).glob(args.label+'-cold*'))
    fresh['run'](args.arch,args.label,cold_only=args.cold_only,candidate_profile=candidate)
    verify(args.arch,args.label,False)
    cold, = [p.name for p in (reports/args.arch).glob(args.label+'-cold*') if p.is_dir() and p not in before]
    verify(args.arch,cold,True)
