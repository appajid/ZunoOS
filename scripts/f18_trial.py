from f18_common import *
ipin='3be6bd6d6d6161706b7d3aada46015d3b05ff24f2ff434ada3cd38d6e6c37b18'
cpin='f4504d2d9fd6951d9583c97efe7bc086a89acd4273bf2b23a0975b2fd5338130'
root=sea/'ZunoOS-1316-r2-clean-rehearsal'
need(root.resolve()==root,'scratch path')
work=root/task
def inputs():
    blob=verify['read_small'](package/'release-index.json',verify['MAX_INDEX'])
    sig=verify['read_small'](evidence/'release-index.cms',65536)
    need(digest(blob)==ipin and digest(sig)==cpin and blob==(evidence/'Offline-Signing/release-index.json').read_bytes(),'index/CMS pins')
    verify['check_index_bytes'](openssl,blob,sig,trust,enrollment)
    doc=json.loads(blob,object_pairs_hook=verify['parse_object'])
    assets={r['path']:r['sha256'] for r in doc['artifacts']}
    inv='inventory/source-inventory.json'
    need(doc['candidate']==candidate and sha(package/inv)==assets[inv]==doc['source_inventory_sha256'],'inventory')
    return read(package/inv)['architectures'],assets
def source(name,assets):
    p=package/name
    s=stamp(p)
    need(p.resolve()==p and not (p.stat().st_mode & 0o222) and sha(p)==assets[name] and stamp(p)==s,'signed input '+name)
    return s
def trace(path,markers):
    t=path.read_text(errors='replace').replace('\r','')
    need(not re.search(r'Kernel panic|Oops:|I/O error|File system check failed|fsck exited|ZUNO_RESCUE_FS REFUSED|EXT4-fs error|F17 simulated|UNCORRECTED|HEALTH_FAILED',t),'fault '+str(path))
    pos=0
    for m in markers:
        need(m in t[pos:],(path,m))
        pos=t.index(m,pos)+len(m)
    return t
