"""Read only directory entries for potential independent feedback. Never open candidate files."""
from f18_common import *
import datetime
report=re.compile(r'feedback|tester|field[ _-]*(test|report)|(?:alpha|beta|user|test|bug|issue|defect)[ _.-]*(?:test|report|review|result|observations|notes)|walkthrough|test[ _-]*log|issue[ _-]*report|bug[ _-]*report',re.I)
zuno=re.compile(r'zuno[ _.-]*os|(?:^|[^a-z])zuno(?:[^a-z]|$)|managed[ _-]?alpha|1[._-]3[._-]16',re.I)
sensitive=re.compile(r'password|passphrase|private|custody|signing|credentials|identity|(^|[-_ ])keys?($|[-_. ])|secrets?|recovery[- _]header',re.I)
def scan(where,mode):
    stat=dict(location=str(where),mode=mode,directories=0,files=0,generic=0,skips=0,entry_errors=0,paths=[])
    if not where.is_dir():stat['unavailable']=True;return stat
    rootdev=where.stat().st_dev
    def visit(d,context=False):
        stat['directories']+=1
        try:
            with os.scandir(d) as entries:
                for ent in entries:
                    try:
                        name=ent.name
                        if name.startswith('.') or sensitive.search(name) or ent.is_symlink() or name.lower().endswith(('.app','.bundle','.photoslibrary','.framework','.sparsebundle','.backupdb','.backup','.git','.kext','.vmdk','.sparseimage')):
                            stat['skips']+=1
                            continue
                        folder=ent.is_dir(follow_symlinks=False)
                        if not folder:stat['files']+=1
                        branded=bool(zuno.search(name))
                        target=bool(report.search(name))
                        if target:stat['generic']+=1
                        if (context or branded or mode=='project') and target or (branded and mode!='project' and re.search(r'alpha|beta|report|feedback|test|review|survey',name,re.I)):
                            stat['paths'].append(str(Path(ent.path).relative_to(where)))
                        if folder and (mode!='inbox' or context or branded) and ent.stat(follow_symlinks=False).st_dev==rootdev:
                            visit(Path(ent.path),context or branded)
                    except OSError:stat['entry_errors']+=1
        except OSError:stat['entry_errors']+=1
    visit(where)
    stat['paths'].sort()
    return stat
lacie=Path('/Volumes/Lacie 4TB')
locations=[(lacie,'volume'),(base.parent,'project'),(scripts.parent,'project'),(Path.home()/'Downloads','inbox'),(Path.home()/'Desktop','inbox'),(sea,'inbox')]
for n,(where,mode) in enumerate(locations):
    r=scan(where,mode)
    write(out/(str(n)+'.json'),r)
    print(n,where,r['directories'],r['files'],r['entry_errors'],len(r['paths']))
