"""Check retained files against their manifests and rerun local admission tests."""
from f17_common import *
inventory={}
for line in (scripts/'f17_inputs.sha256').read_text().splitlines():
    digest,name=line.split('  ',1)
    m=hd.parent/name
    need(sha(m)==digest,name)
    root=m.parent.parent if name.startswith('f16-') else m.parent
    files=set()
    for entry in m.read_text().splitlines():
        check,relative=entry.split('  ',1)
        file=root/relative
        need(not Path(relative).is_absolute() and '..' not in Path(relative).parts and file.resolve().is_relative_to(root.resolve()),relative)
        need(file not in files and file.is_file() and sha(file)==check,str(file))
        files.add(file)
    inventory[name]=dict(entries=len(files),sha256=digest)
    print(name,len(files))
test=subprocess.run([sys.executable,'-B','-m','unittest','-v','test_release_readiness'],cwd=scripts,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
print(test.stdout[-160:])
test.check_returncode()
save(hd/'inventory.json',dict(manifests=inventory,total=sum(i['entries'] for i in inventory.values()),tests=test.stdout))
