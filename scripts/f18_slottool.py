"""Build isolated comparison binaries only. No installer modifications."""
from core06 import *
need(arch=='both','CPU pair')
compiler=runpy.run_path(str(scripts/'build-storage-profiles.py'))
build=compiler['build']
build.__globals__['bulk']=scratch
build.__globals__['reports']=out
build(task)
staged=scratch/('build-'+task)
need(sha(staged/'source/rescue/src/main.rs')==sha(scripts.parent/'rescue/src/main.rs'),'rescue source')
bins={}
for cpu in arches:
    d=staged/'bin'/cpu
    subprocess.run(['shasum','-a','256','--quiet','-c','SHA256SUMS'],cwd=d,check=True)
    bins[cpu]=sha(d/'zuno-rescue')
    (d/'zuno-rescue').chmod(0o500)
write(out/'verified.json',dict(source=sha(staged/'source/rescue/src/main.rs'),tools=bins,release=False))
print('Built isolated rescue tools only',bins)
