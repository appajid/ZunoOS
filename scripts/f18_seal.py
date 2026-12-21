"""Freeze a private pre-signing report. All recorded job failures stay visible."""
from f18_common import *
root=evidence
jobs=sorted((read(p) for p in root.glob('*/serial.json')),key=lambda s:s['start'])
for a,b in zip(jobs,jobs[1:]):need(a['end']<=b['start'],'job overlap')
for s in jobs:
    need(not s['collisions'],'exclude and repeat competing work before reporting')
write(root/'execution.json',jobs)
data=read(completed('kit','both')/'receipt.json')
doc=read(package/'release-index.json')
need(sha(package/'release-index.json')==data['index']==sha(root/'Offline-Signing/release-index.json'),'index identity')
need(sha(root/'Offline-Signing/SHA256SUMS')==data['kit_manifest'],'kit identity')
need(not (package/'release-index.cms').exists() and not (root/'release-index.cms').exists(),'pre-signing only')
proof={}
links=[]
for a in arches:
    b=read(completed('build',a)/'build.json')
    c=completed('check',a)
    r=completed('boot',a)
    v=completed('verify',a)
    p=completed('preflight',a)
    need(read(p/'verified.json')['index']==data['index'] and sha(p/(a+'.serial.log'))==read(p/'verified.json')['serial_sha256'],'guest logs')
    need(next(x['sha256'] for x in doc['artifacts'] if x['path']==media(a))==b['sha256'],'released identity')
    proof[a]=b
    label='x86-64' if a=='amd64' else 'ARM64'
    targets=[('Rescue',r/'rescue.log'),('Damage',c/'damaged.log'),('Missing',c/'missing.log'),
             ('Incomplete',c/'incomplete.log'),('Status 4',c/'status4.log'),('Status 8',c/'status8.log'),
             ('Desktop',v/a/'desktop/boot.log'),('Readback',p/(a+'.serial.log'))]
    links.append('| '+label+' | '+' | '.join('['+name+']('+str(path.relative_to(root))+')' for name,path in targets)+' |')
src=root/'source'
src.mkdir()
for f in [*scripts.glob('f18_*'),scripts/'f17_replay_transcripts.py',scripts.parent/'config/installer/rescue-root-check.sh']:
    need(f.is_file() and not f.is_symlink(),'source')
    shutil.copyfile(f,src/f.name)
orig=root/'original'
orig.mkdir()
early=base/'f17-isolated-r1'
for a in arches:
    old=early/a/'fixture-1/rescue.log'
    need(sha(old)==read(early/'review-6/original-warnings.json')[str(old)]['sha256'],'F17 original warning log')
    shutil.copyfile(old,orig/(a+'.log'))
    shutil.copyfile(early/a/'fixture-1/independent-fsck.log',orig/(a+'-source.log'))
report=f"""# ZunoOS 1.3.16 · QEMU rescue revision 2

17 December 2026 · Private validation · **Pre-signing checks passed. Beta remains on hold.**

Both new standalone raw images booted from their own rebuilt initramfs and verified their signed installation payloads. The package copies matched those exact images in independent QEMU readbacks. The revision 2 index has no production signature yet.

| Guest | Clean | Damaged | Missing checker | Partial check | Exit 4 | Exit 8 | Control | Package |
|---|---|---|---|---|---|---|---|---|
{chr(10).join(links)}

## Findings

* The original read-only boot requested a write-capable check on C2ROOT. It returned 8, logged “File system check failed but did not detect errors”, waited five seconds and returned success. See the preserved [x86-64](original/amd64.log) and [ARM64](original/arm64.log) logs and [extracted source](original/amd64-source.log). Earlier clean offline checks did not qualify that behavior.
* Revision 2 repacks the complete rescue initramfs with the [tested guard](source/rescue-root-check.sh). It requires a successful forced read-only ext4 check, five ordered passes, the C2ROOT summary and no unexpected output. It refuses to mount the root on uncertainty. Requalify the output parser when changing e2fsck, its locale or label. The guard does not authenticate the image.
* The builder compared the unpacked rebuilt contents, root file inventory outside the initramfs, kernel, GRUB and hashes before and after partition 3. No changes to the installer template, desktop or RAUC bundles. Initramfs sizes changed from 12,642,624 to 12,179,649 bytes on x86-64 and from 12,381,137 to 12,088,584 on ARM64. The raw disk geometry is unchanged.
* Both boots ran all five passes before mount, opened a working rescue console, checked read-only devices and mounts, verified the enrolled rescue signature and hashed the full template, pin, signature, initramfs and operator file. Both powered down cleanly. ARM64 retained the earlier firmware TPM and GRUB serial warnings. They did not prevent the console or checks.
* Ten independent fault boots used disposable qcow2 children. A real inode count discrepancy returned zero with a warning. A copy lacked fsck.ext4. The other copies used a checker returning zero after only pass 1, or returning 4 or 8. All stopped before local-bottom and powered down without the rescue console. No fault path was packaged. Both signed template documents were accepted, and swapping architectures produced explicit CMS content errors. All 28 transcript checks passed.
* Separate unmodified 1.3.16 B controls used four vCPUs and 4 GiB each. Both reached health confirmation, login, desktop capture and power-off without a retry. Existing desktop checkpoints were used. No new blank-disk installation, rollback, physical hardware or sustained-load qualification was performed.
* Independent x86-64 and ARM64 validation guests checked C2ROOT and C2PAYLOAD while unmounted and read-only, then read back the indexed files for their CPU, the shared files and the index. The harness ended each validation VM after its explicit success marker and command result. These pre-signing checks validate content and public enrollment. Verify the owner's returned index CMS and altered-index refusal separately.
* The [first x86-64 test](boot-amd64-1/rescue.log) compared the unprefixed stored pin to the signed document digest. The verifier signs the version header plus the pin. The corrected test derives the raw file digest from the authenticated document and checks the signed digest separately. The first dependent fault test stopped before boot because a clean boot receipt was required. The same image passed both repeats. [Execution ledger](execution.json) records every preceding task including failures. The shared F17 lock serialized image scans, hashes and VM jobs. One-second process polling detected no competing monitored jobs. Short external activity can escape polling.

## Identifiers and next gate

The private package is at /Volumes/Seagate/ZunoOS-managed-alpha-1.3.16-qemu-r2. No deployment, publishing, private-key access or change to the original signed package occurred. The 1.3.10 installer template and signed 1.3.16 desktop update keep their existing signatures.

| Item | SHA-256 |
|---|---|
| x86-64 rescue | {proof['amd64']['sha256']} |
| ARM64 rescue | {proof['arm64']['sha256']} |
| Revision 2 release index | {data['index']} |
| Offline kit SHA256SUMS | {data['kit_manifest']} |

[Offline instructions](Offline-Signing/Instructions.txt) · [Unsigned release index](Offline-Signing/release-index.json) · [Signer refusal tests]({completed('kit','both').name}/dry-run.json)

The signing script was tested with an incorrect digest, a modified document and absent custody. No signature was produced. Physical ARM64 stays pending. Candidate-specific hardware review, earlier reliability concerns and independent Alpha feedback remain open.
"""
for link in re.findall(r'\]\(([^)]+)\)',report):need((root/link).is_file(),link)
write(root/'Verified-results.md',report)
files=sorted(p for p in root.rglob('*') if p.is_file() and not p.is_relative_to(out) and not p.name.startswith('.'))
need(all(not p.is_symlink() and p.stat().st_size<16*1024**2 for p in files),'unexpected evidence')
write(root/'Evidence-SHA256SUMS',''.join(f'{sha(p)}  {p.relative_to(root)}\n' for p in files))
subprocess.run(['/usr/bin/shasum','-a','256','--quiet','-c','Evidence-SHA256SUMS'],cwd=root,check=True)
print('Rechecked',len(files),'files',sha(root/'Evidence-SHA256SUMS'))
