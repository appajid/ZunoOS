"""Recheck both QEMU traces, disk lineage, signed identities and persisted Android rows."""
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import subprocess

scripts=Path(__file__).resolve().parent
test=runpy.run_path(str(scripts/'check-1316-automatic-rollback.py'))
signed,logs,disks,sha,read,require=(test[k] for k in ('signed','logs','disks','sha','read','require'))


def verify_cms(arch):
    ssl='/opt/homebrew/opt/openssl@3/bin/openssl'
    trust=scripts.parent/'build/a33-managed-alpha-r1/public/update'
    subprocess.run([ssl,'verify','-x509_strict','-check_ss_sig','-crl_check','-trusted',trust/'ca.pem',
                    '-CRLfile',trust/'crl.pem',trust/'leaf.pem'],check=True)
    for root in (signed['prior']['work'],signed['work']):
        cms=root/'public-signatures'/(arch+'-update.cms')
        decoded=subprocess.check_output([ssl,'cms','-verify','-binary','-inform','DER','-purpose','any',
            '-x509_strict','-nointern','-no-CApath','-no-CAstore','-CAfile',trust/'ca.pem',
            '-certfile',trust/'leaf.pem','-in',cms])
        require(decoded==(root/arch/'update-manifest.raucm').read_bytes(),'CMS manifest')
        slot='B' if root==signed['work'] else 'A'
        cfg=signed['config'](root/arch/'update-manifest.raucm')
        require(cfg['update']['version']==('1.3.16' if slot=='B' else '1.3.15') and
                cfg['update']['compatible']==f'zunoos-managed-alpha-{arch}-update','Manifest identity')
        require(read(signed['logs']/arch/'roots.json')[slot]['prefix_sha256']==cfg['image.rootfs']['sha256'],'Signed payload')


def boot_times(out):
    # Linux uptime begins again on reboot. Do not sum across firmware or disk unlocks.
    trace=(out/'fallback/boot.log').read_text(errors='replace')
    def event(marker):
        matches=re.findall(r'\[\s*([0-9.]+)\][^\n]*?'+re.escape(marker),trace)
        require(len(matches)==1,marker)
        return float(matches[0])
    failed=event('HEALTH_FAILED slot=B version=1.3.16')
    restart=event('reboot: Restarting system')
    require(restart>failed,'Restart after failure')
    healthy=event('HEALTHY slot=A version=1.3.15')
    return [f'  B guest uptime      health failed at {failed:.2f}s, restart at {restart:.2f}s',
            f'  A guest uptime      healthy at {healthy:.2f}s after kernel start']


def inspect(arch):
    out,folder=logs/arch,disks/arch
    prior=signed['logs']/arch
    source=read(out/'source.json')
    parent=Path(source['source'])
    note=read(prior/'baseline.json')['note']
    require(parent==signed['disks']/arch/'install.qcow2' and source['request']==signed['pin'] and
            source['proof']==signed['check_proof'](arch)==read(signed['logs']/'signed-bundle-verification.json')['architectures'][arch] and
            source['install_log_sha256']==sha(prior/'install/boot.log'),'Source identity')
    verify_cms(arch)
    for name in ('trial','fallback','cold'):
        child=folder/(name+'.qcow2')
        info=json.loads(subprocess.check_output(['qemu-img','info','--output=json',child]))
        require(not child.stat().st_mode & 0o222 and
                Path(info['full-backing-filename']).resolve()==parent.resolve(),'Unexpected disk chain')
        parent=child
    armed=(out/'fixture.log').read_text(errors='replace')
    for key in ('ORDER=B A','B_OK=1','B_TRY=0','SIGNED_B_TRIAL_SESSION_FAULT_ARMED','reboot: Power down'):
        require(key in armed,key)
    for phase in ('fallback','cold'):
        profile=read(out/phase/'qemu-profile.json')
        require(profile['arch']==arch and profile['vcpus']==4 and profile['memory_mib']==4096,'QEMU profile')
        require(read(out/(phase+'.json'))==test['assert_boot'](out,phase,note),'Boot evidence')
    roots=read(out/'before.json')
    require(roots==read(out/'after.json')==read(prior/'roots.json'),'Full root partition comparison')
    points=read(out/'note-records.json')
    original=read(prior/'note-records.json')['seed']
    require(set(points)=={'seed','staged','fallback','cold'} and all(v==original for v in points.values())
            and original['note']==note and any(t=='NoteContents' and row[1]==note for t,row in original['records']),
            'Note records mismatch')
    audit=(out/'notepad-audit.log').read_text(errors='replace')
    require(audit.count('POINT_OPEN')==4 and 'reboot: Power down' in audit,'Read-only audit')
    row_hash=hashlib.sha256(json.dumps(original['records'],separators=(',',':')).encode()).hexdigest()
    return [arch+' QEMU   PASS', *boot_times(out), '  Recovered note      '+note,
            '  Note rows SHA-256   '+row_hash,
            '  Manifest SHA-256    '+source['proof']['manifest_sha256'],
            '  Full A SHA-256      '+roots['A']['partition_sha256'],
            '  Full B SHA-256      '+roots['B']['partition_sha256'],
            '  Screenshots         '+arch+'/fallback/opened.png and '+arch+'/cold/opened.png','']


def main():
    os.umask(0o077)
    previous=signed['logs']
    require(sha(previous/'Evidence-SHA256SUMS')=='ea56dbd82f3f3e4c0cac30da435a37f07aad7eedd31849d4b8ae02a54afa4830','Prior evidence pin')
    subprocess.run(['shasum','-a','256','--quiet','-c','Evidence-SHA256SUMS'],cwd=previous,check=True)
    lines=['ZunoOS Managed Alpha 1.3.16  |  Automatic rollback to 1.3.15',
           '13 December 2026  |  Four vCPUs and 4096 MiB RAM per QEMU desktop','',
           'Both guests rejected the failed B trial and restarted once. The bootloader',
           'selected A and the system confirmed 1.3.15 healthy. The next cold boot',
           'selected A directly. Android Notepad opened the saved note from its launcher',
           'icon in tablet layout on both A boots. Neither boot reinstalled the app.','']
    for arch in ('amd64','arm64'):
        lines.extend(inspect(arch))
    lines.extend(['Method and scope',
        'Guest uptime starts over with each kernel. These numbers exclude firmware',
        'time and are not end-to-end recovery durations.',
        'Each frozen parent was captured after the desktop picker verified and staged',
        'the signed 1.3.16 update but before B booted. The signed rescue environment',
        'masked the graphical session on B only, on a disposable child. It verified',
        'that GRUB order and trial counters were unchanged when the fault was added.',
        'Normal encrypted-disk unlocks were supplied. No operator selected A or',
        'requested the restart. Slot B was never marked healthy in either trial.',
        'The B-only mask remains confined to these test overlays. Do not reuse them',
        'as ordinary update targets without removing the injected fault first.','',
        'Both versions passed CMS verification against the enrolled update leaf.',
        'Certificate chain and revocation checks passed.',
        'Both full root partitions matched the staged disk at the end of the',
        'additional cold boot. The original signed-test hashes also matched.',
        'Signed rescue checked read-only copies of the original, staged, recovered',
        'and cold-booted disks. SQLite integrity checks passed at all four points.',
        'Content and metadata matched exactly. Row hashes cover compact JSON of the',
        'matched rows. The reading-pane screenshots were checked separately.','',
        'On ARM64 the full-screen text extraction reported gest. The isolated',
        'reading panes, visual review and original database rows all show east.',
        'Keep the original OCR files alongside the screenshots for comparison.','',
        'This tests a graphical session failure during a trial boot. It does not',
        'resolve the earlier x86-64 kernel panic. Physical ARM64 remains pending.',
        'Large test disks are stored at '+str(disks)+'.'])
    checks=[scripts/'check-1316-automatic-rollback.py', Path(__file__),
            scripts/'check-signed-1316-notepad.py',scripts/'test-picker-1312-auto-rollback.py',
            scripts/'fresh-apps-ui.py', scripts/'audit-1314-fresh-apps.py']
    (logs/'Test-inputs.json').write_text(json.dumps(dict(
        signed_evidence_sha256=sha(previous/'Evidence-SHA256SUMS'),
        scripts={p.name:sha(p) for p in checks},
        public_signatures={arch:{ver:sha(root/'public-signatures'/(arch+'-update.cms'))
            for ver,root in [('1.3.15',signed['prior']['work']),('1.3.16',signed['work'])]}
            for arch in ('amd64','arm64')}),indent=2)+'\n')
    (logs/'Verified-results.txt').write_text('\n'.join(lines)+'\n')
    sums=logs/'Evidence-SHA256SUMS'
    files=sorted(p for p in logs.rglob('*') if not p.is_symlink() and p.is_file() and p!=sums and p.name!='.DS_Store')
    sums.write_text(''.join(f'{sha(p)}  {p.relative_to(logs)}\n' for p in files))
    subprocess.run(['shasum','-a','256','--quiet','-c',sums.name],cwd=logs,check=True)
    print(len(files),'files verified',sha(sums))


if __name__=='__main__':
    main()
