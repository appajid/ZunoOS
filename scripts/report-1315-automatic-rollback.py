"""Recheck both QEMU traces, disk lineage, signed identities and persisted Android rows."""
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess

scripts=Path(__file__).resolve().parent
test=runpy.run_path(str(scripts/'check-1315-automatic-rollback.py'))
signed,logs,disks,sha,read,require=(test[k] for k in ('signed','logs','disks','sha','read','require'))


def inspect(arch):
    out,folder=logs/arch,disks/arch
    prior=signed['logs']/arch
    source=read(out/'source.json')
    parent=Path(source['source'])
    note=read(prior/'baseline.json')['note']
    require(parent==signed['disks']/arch/'install.qcow2' and source['request']==signed['pin'] and
            source['proof']==read(prior/'baseline.json')['proof'] and
            source['install_log_sha256']==sha(prior/'install/boot.log'),'Source identity')
    for name in ('trial','fallback','cold'):
        child=folder/(name+'.qcow2')
        info=json.loads(subprocess.check_output(['qemu-img','info','--output=json',child]))
        require(not child.stat().st_mode & 0o222 and
                Path(info['full-backing-filename']).resolve()==parent.resolve(),'Unexpected disk chain')
        parent=child
    armed=(out/'fixture.log').read_text(errors='replace')
    for key in ('ORDER=A B','A_OK=1','A_TRY=0','SIGNED_A_TRIAL_SESSION_FAULT_ARMED','reboot: Power down'):
        require(key in armed,key)
    for phase in ('fallback','cold'):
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
    return [arch+' QEMU   PASS', '  Recovered note      '+note,
            '  Note rows SHA-256   '+row_hash,
            '  Manifest SHA-256    '+source['proof']['manifest_sha256'],
            '  Full A SHA-256      '+roots['A']['partition_sha256'],
            '  Full B SHA-256      '+roots['B']['partition_sha256'],
            '  Screenshots         '+arch+'/fallback/opened.png and '+arch+'/cold/opened.png','']


def main():
    os.umask(0o077)
    previous=signed['logs']
    require(sha(previous/'Evidence-SHA256SUMS')=='9c6302a7b2e05072444bfe4459989c290d7051d1ad5d2def69cdd05642e27e07','Prior evidence pin')
    subprocess.run(['shasum','-a','256','--quiet','-c','Evidence-SHA256SUMS'],cwd=previous,check=True)
    lines=['ZunoOS Managed Alpha 1.3.15  |  Automatic rollback to 1.3.14',
           '12 December 2026  |  Four vCPUs and 4096 MiB RAM per QEMU desktop','',
           'Both guests rejected the failed A trial and restarted once. The bootloader',
           'selected B and the system confirmed 1.3.14 healthy. The next cold boot',
           'selected B directly. Android Notepad opened the saved note from its launcher',
           'icon in tablet layout on both B boots. Neither boot reinstalled the app.','']
    for arch in ('amd64','arm64'):
        lines.extend(inspect(arch))
    lines.extend(['Method and scope',
        'Each frozen parent was captured after the desktop picker verified and staged',
        'the signed 1.3.15 update but before A booted. The signed rescue environment',
        'masked the graphical session on A only, on a disposable child. It verified',
        'that GRUB order and trial counters were unchanged when the fault was added.',
        'Normal encrypted-disk unlocks were supplied. No operator selected B or',
        'requested the restart. Slot A was never marked healthy in either trial.',
        'The A-only mask remains confined to these test overlays. Do not reuse them',
        'as ordinary update targets without removing the injected fault first.','',
        'Both full root partitions matched the staged disk after recovery and the',
        'additional cold boot. The original signed-test hashes also matched.',
        'Signed rescue checked read-only copies of the original, staged, recovered',
        'and cold-booted disks. SQLite integrity checks passed at all four points.',
        'Content and metadata matched exactly. Row hashes cover compact JSON of the',
        'matched rows. The reading-pane screenshots were checked separately.','',
        'This tests a graphical session failure during a trial boot. It does not',
        'resolve the earlier x86-64 pre-signing kernel panic. Physical ARM64 remains pending.',
        'Large test disks are stored at '+str(disks)+'.'])
    (logs/'Verified-results.txt').write_text('\n'.join(lines)+'\n')
    sums=logs/'Evidence-SHA256SUMS'
    files=sorted(p for p in logs.rglob('*') if not p.is_symlink() and p.is_file() and p!=sums and p.name!='.DS_Store')
    sums.write_text(''.join(f'{sha(p)}  {p.relative_to(logs)}\n' for p in files))
    subprocess.run(['shasum','-a','256','--quiet','-c',sums.name],cwd=logs,check=True)
    print(len(files),'files verified',sha(sums))


if __name__=='__main__':
    main()
