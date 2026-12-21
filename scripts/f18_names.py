from f18_common import *
# Check looser naming, including reports without the project name. No file reads.
def catalog(location,mode):
    tag=re.compile(r'zuno|1[._ -]3[._ -]16|managed[ _.-]*alpha',re.I)
    pair=re.compile(r'(?:alpha|beta).{0,24}(?:tester|feedback|report|issue|testing|survey|bug|repro|impression|results?|notes?)|(?:tester|feedback|report|survey|bug|results?).{0,24}(?:alpha|beta)|tester.{0,12}(?:feedback|report|notes?|results?)',re.I)
    ext={'.md','.rtf','.txt','.html','.doc','.docx','.pdf','.pages','.eml','.odt','.ods','.xlsx','.csv','.zip','.rtfd','.json','.log','.numbers'}
    private=re.compile(r'passphrase|password|private|custody|signing|credential|secret|enrollment|keychain|(^|[^a-z])keys?($|[^a-z])',re.I)
    counts=dict(dirs=0,files=0,errors=0,skipped=0)
    hints=set()
    def error(exc): counts['errors']+=1
    for path,dirs,files in os.walk(location,onerror=error,followlinks=False):
        d=Path(path)
        counts['dirs']+=1
        for item in dirs.copy()+files:
            folder=item in dirs
            if item.startswith('.') or private.search(item) or item.lower().endswith(('.app','.backupdb','.bundle','.photoslibrary','.framework','.sparsebundle')) or (d/item).is_symlink():
                counts['skipped']+=1
                if folder:dirs.remove(item)
                continue
            if not folder:counts['files']+=1
            rel=(d/item).relative_to(location)
            if folder and mode=='inbox' and not tag.search(str(rel)) and not pair.search(str(rel)):dirs.remove(item)
            if (pair.search(item) or (tag.search(str(rel)) and (folder and tag.search(item) or Path(item).suffix.lower() in ext))):
                hints.add(str(rel))
    return dict(location=str(location),**counts,candidates=sorted(hints))
for idx,l in enumerate([Path('/Volumes/Lacie 4TB'),Path.home()/'Desktop',Path.home()/'Downloads',base.parent.parent]):
    r=catalog(l,'volume' if not idx else 'inbox')
    if idx==3:r['candidates']=[p for p in r['candidates'] if not p.startswith('ZunoOS/')]
    write(out/(str(idx)+'.json'),r)
    print(idx,r['dirs'],r['files'],r['errors'],len(r['candidates']))
