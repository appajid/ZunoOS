"""Test public index CMS candidates, including prior filenames, without copying them."""
from core06_r5_index import *
need(arch=='both','host')
project=base.parent
errors=[]
candidates=set()
for folder,dirs,files in os.walk(project,onerror=errors.append):
    dirs[:]=[d for d in dirs if not d.startswith('.') and not any(t in d.lower() for t in ('private','custody','secret','password','keychain'))]
    for n in files:
        if n.startswith('.') or not n.lower().endswith('.cms'):continue
        f=Path(folder)/n
        if 'index' in n.lower() or 'rescue-1.3.19-r5' in folder.lower() or f.lstat().st_mtime>=index_path.stat().st_mtime:
            candidates.add(f)
need(not errors,'incomplete directory walk')
records=[]
cmd=[openssl,'cms','-verify','-binary','-inform','DER','-x509_strict','-purpose','any','-nointern','-no-CApath','-no-CAstore',
     '-CAfile',trust/'bootstrap/ca.pem','-certfile',trust/'bootstrap/leaf.pem','-content',index_path]
for f in sorted(candidates):
    need(f.resolve()==f and f.is_file(),'canonical path')
    data=verify['read_small'](f,65536)
    proc=subprocess.run(cmd,input=data,capture_output=True)
    accepted=proc.returncode==0 and proc.stdout==blob
    if accepted:
        verify['check_index_bytes'](openssl,blob,data,trust,enrollment)
    records.append(dict(file=str(f.relative_to(project)),sha256=digest(data),matches=accepted,
                       content_error=b'CMS_verify:content verify error' in proc.stderr))
need(sha(index_path)==ipin and frozen5()==(frozen,pins),'unchanged R5')
matches=[v for v in records if v['matches']]
write(out/'search.json',dict(expected=str(sigpath),present=sigpath.is_file(),index=ipin,enrollment=enrollment,
    scope='Public index CMS files and recent CMS files under ZunoOS on HD2. Hidden and private directories excluded.',
    files=records,matches=matches,physical_arm64='pending',release=False))
print(len(records),'public candidates,',len(matches),'matches',matches)
