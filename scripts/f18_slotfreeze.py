from core06 import *
inv,assets=inputs()
blobs=proofs()
audit=good('slotrecord','both')
subprocess.run(['shasum','-a','256','--quiet','-c','SHA256SUMS'],cwd=audit,check=True)
src=read(prior/'inventory/source-inventory.json')
src.update(prior_index_sha256=ipin,update_version='1.3.19',update_signing_request_sha256=request,
           rebuild='R2 rescue unchanged. Slot confirmation readiness and version added to both R2 update roots.')
need(not os.path.lexists(release),'existing freeze')
folder=scratch/task
folder.mkdir()
for sub in ('docs','evidence','inventory'):(folder/sub).mkdir()
guide='docs/Rescue-operator.txt'
need(sha(prior/guide)==assets[guide],'rescue guide')
shutil.copyfile(prior/guide,folder/guide)
write(folder/'docs/Version-and-scope.txt','''ZunoOS 1.3.19 Managed Alpha QEMU revision 1
Private test package. No distribution, USB or physical installation.
Use disposable offline VMs. Start the read-only 1.3.16 revision 2 rescue
image for your architecture and provision a blank disk with 1.3.10 on A.
Use the desktop picker for the corresponding signed 1.3.19 update to B.
The installer and template remain unchanged. Verify the detached release
index and all listed hashes before use. No physical ARM64 qualification.
''')
src['git_head_reference']=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
src['provenance_scope']='Working-tree build, HEAD alone does not identify untracked sources. Hashes cover the archived candidate build inputs.'
source_dir=good('slotkit','both')/'source'
src['build_inputs']={p.name:sha(p) for p in sorted(source_dir.iterdir()) if p.is_file()}
summary={}
expected={}
for cpu in arches:
    (folder/'media'/cpu).mkdir(parents=True)
    signed,r=get_bundle(cpu)
    need(digest(blobs[cpu])==r['cms'] and sha(kit/(cpu+'-update-manifest.raucm'))==r['manifest'],'proofs')
    target=src['architectures'][cpu]
    target.update(root_sha256=r['root'],root_bytes=r['size'],update=dict(cms_sha256=r['cms'],manifest_sha256=r['manifest'],bundle_sha256=r['bundle_sha256'],bundle_bytes=r['bytes']))
    need(target['rescue']['sealed_installer_sha256']==assets[media(cpu)],'installer identity')
    for source_file,key,expected_hash in ((prior/media(cpu),media(cpu),assets[media(cpu)]),(signed,update(cpu),r['bundle_sha256'])):
        dest=folder/key
        before=stamp(source_file)
        need(source_file.resolve()==source_file and not source_file.stat().st_mode&0o222,'source')
        copy=subprocess.run(['/bin/cp','-c',source_file,dest],capture_output=True)
        if copy.returncode:
            need(not dest.exists(),'incomplete clone')
            shutil.copyfile(source_file,dest)
        need(before==stamp(source_file) and dest.stat().st_ino!=source_file.stat().st_ino and sha(dest)==expected_hash,key)
        expected[key]=expected_hash
        print('Verified copy',key,flush=True)
    trial=read(good('slotlive',cpu)/'verified.json')
    need(trial['installed'] and trial['root']==r['root'],'signed tests')
    summary[cpu]=dict(scope='Earlier signed B to A trial, not blank install evidence',boots=[{k:x[k] for k in ('case','slot','version','log')} for x in trial['boots']])
write(folder/'evidence/Signed-update-validation.json',summary)
write(folder/'inventory/source-inventory.json',src)
rows=[]
for f in sorted(folder.rglob('*')):
    if f.is_file():
        f.chmod(0o400)
        path=f.relative_to(folder).as_posix()
        if path not in expected:expected[path]=sha(f)
        a,kind=verify['MEDIA'].get(path,('all','support'))
        rows.append(dict(path=path,arch=a,kind=kind,bytes=f.stat().st_size,sha256=expected[path]))
need(len(rows)==8,'count')
index=folder/'release-index.json'
write(index,dict(schema=1,candidate=identity,channel='managed-alpha',version='1.3.19',track='qemu-alpha',enrollment_sha256=enrollment,source_inventory_sha256=expected['inventory/source-inventory.json'],artifacts=rows))
expected[index.name]=sha(index)
sums=folder/'SHA256SUMS'
write(sums,''.join(f'{expected[k]}  {k}\n' for k in sorted(expected)))
for f in (index,sums):f.chmod(0o400)
receipt=dict(index=sha(index),checksums=sha(sums),candidate=identity)
need(not os.path.lexists(release),'new path')
folder.rename(release)
write(out/'pending.json',receipt)
print(receipt)
