"""Qualify the owner-signed dpkg backup update and operator rollback on a single disk lineage."""
import argparse
import configparser
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import tempfile
import time

scripts = Path(__file__).resolve().parent
gate = runpy.run_path(str(scripts/'check-1312-r2-dpkg-backup.py'))
release, session, require, check = (gate[k] for k in ('release','session','require','check'))
bulk, evidence = gate['candidate_paths']()
disks, logs = bulk/'signed-tests', evidence/'signed-tests'
files = ('alternatives.tar.0','dpkg.arch.0','dpkg.diversions.0','dpkg.statoverride.0','dpkg.status.0')
pin = '7846ff6f420aed7533bd51c4e14acf6dd234d8aaf2e1e3352e3f76a2289cd7d1'


def read(path):
    return json.loads(path.read_bytes())


def preflight(arch):
    source = gate['bulk']/arch/'live-1.qcow2'
    require(source.is_file() and not source.stat().st_mode & 0o222,'Frozen parent')
    req = evidence/'Offline-Signing/signing-request.json'
    record = read(evidence/'signed-bundle-verification.json')
    require(record['request_sha256']==release['sha'](req)==pin,'Reviewed request')
    proof = record['architectures'][arch]
    name = arch+'-update-manifest.raucm'
    require(proof['manifest_sha256']==release['sha'](evidence/arch/'update-manifest.raucm')==read(req)['inputs'][name],
            'Reviewed manifest')
    require(proof['cms_sha256']==release['sha'](evidence/'public-signatures'/(arch+'-update.cms')),'CMS bytes')
    require(proof['bundle_sha256']==release['sha'](evidence/arch/'media/managed-alpha.raucb'),'Signed bundle readback')
    b_digest = session['authenticated_slot_b_digest'](arch)
    source_hash = session['retry']['rollback']['trial']['hash_root'](source,disks/arch,0,'B')
    require(source_hash['partition_sha256']==b_digest,'Starting signed B')
    rescue = release['package']/'media'/arch/'managed-alpha-rescue.img'
    expected_rescue = read(evidence/arch/'bundle-audit/verified.json')['rescue_sha256']
    require(release['sha'](rescue)==expected_rescue,'Signed rescue media')
    out = logs/arch/'fixture'
    out.mkdir()
    image = disks/arch/'fixture.qcow2'
    require(not image.exists(),'Fresh child for instrumentation')
    subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',source,image],check=True)
    with tempfile.TemporaryDirectory(dir=disks/arch) as tmp:
        gate['pressure']['control']['prepare_serial_fixture'](arch,image,out,rescue,arch,'raw',Path(tmp))
    image.chmod(0o400)
    print(arch,'signed source and bundle checked',flush=True)


def snapshot(ui, phase):
    g = ui.guest
    begin = g.log.stat().st_size
    check(g, 'test "$(findmnt -no SOURCE /state)" = /dev/mapper/zuno-state; '
          'test "$(stat -c %a:%u:%g /state/dpkg-backups)" = 700:0:0; cd /state/dpkg-backups; '
          'for f in '+' '.join(files)+'; do test -f "$f"; test ! -L "$f"; '
          'sha256sum "$f"; stat -c "BACKUP_META %n %i %s %Y %Z %u %g %a" "$f"; done')
    with g.log.open('rb') as f:
        f.seek(begin)
        text = f.read().decode()
    result = {}
    for name in files:
        digest, = re.findall(r'(?m)^([a-f0-9]{64})  '+re.escape(name)+r'\s*$',text)
        metadata, = re.findall(r'(?m)^BACKUP_META '+re.escape(name)+r' ([\d ]+)\s*$',text)
        result[name] = dict(sha256=digest,metadata=metadata.strip())
    (ui.out/(phase+'.json')).write_text(json.dumps(result,indent=2)+'\n')
    return result


def identity(ui, version, slot):
    ui.event('SYSTEM_SNAPSHOT valid=1',lambda:ui.q.key('f12'))
    require(f'version={version} slot={slot}' in ui.guest.wait('\n').decode(),'Reported identity')
    require(f'{version} | slot {slot}' in ui.snap('system'),'Visible identity')


def install(ui, arch, proof):
    snapshot(ui,'before')
    identity(ui,'1.3.12','B')
    install_from_picker(ui, proof)
    require(snapshot(ui,'after-install')==read(ui.out/'before.json'),'Staging changed backups')


def install_from_picker(ui, proof):
    ui.event('ZUNO_UPDATE_UI FILES count=1',lambda:ui.q.key('u'))
    ui.q.key('ret')
    require('managed-alpha.raucb' in ui.snap('review').lower(),'Selected signed bundle')
    ui.event('ZUNO_UPDATE_UI SUBMITTED',lambda:ui.q.key('ret'))
    ui.guest.wait('ZUNO_TRUST VERIFIED manifest_sha256='+proof['manifest_sha256']+' payload_verity=1',timeout=650)
    ui.guest.wait('INSTALL_WORKER_COMPLETE verified_exit=0',timeout=650)
    deadline = time.monotonic()+120
    while time.monotonic()<deadline:
        ui.event('ZUNO_DESKTOP CONTROL_REPLY',lambda:ui.q.key('r'))
        if b'ZUNO_UPDATE_UI READY' in ui.guest.log.read_bytes():
            break
        time.sleep(1)
    else:
        raise ValueError('Missing desktop installation result')
    ui.snap('installed')
    ui.event('SYSTEM_SNAPSHOT valid=1',lambda:ui.q.key('esc'))
    ui.q.key('esc')


def run(arch,stage):
    base = disks/arch
    out = logs/arch
    base.mkdir(parents=True,exist_ok=True)
    out.mkdir(parents=True,exist_ok=True)
    if stage=='fixture':
        preflight(arch)
        return
    proof = read(evidence/'signed-bundle-verification.json')['architectures'][arch]
    phase = {'install':('fixture','1.3.12','B'), 'updated':('install','1.3.13','A'),
             'restored':('updated','1.3.12','B'),'ordinary':('restored','1.3.12','B')}
    parent,version,slot = phase[stage]
    def workflow(ui):
        if stage=='install':
            install(ui,arch,proof)
            return
        identity(ui,version,slot)
        ui.q.key('esc')
        if stage=='ordinary':
            return
        original = read(out/'install/before.json')
        require(snapshot(ui,'retained')==original,'Changed backups on '+stage)
        if stage=='updated':
            gate['verify_backup'](ui)
            require(snapshot(ui,'after-service')==original,'Backup service replaced files')
            check(ui.guest,'rauc status mark-active other; systemctl stop rauc.service; sync; '
                  'grub-editenv /boot-state/grub/grubenv list | grep -Fx "ORDER=B A"')
    setup = None if stage=='ordinary' else (gate['pressure']['restore_boot'] if stage=='restored' else gate['console'])
    session['desktop']['exercise'](arch,'desktop',stage,parent,'reboot',location=(disks,logs),
        expected_version=version, expected_slot=slot, qa_serial_setup=setup, workflow=workflow,
        update_folder=(evidence/arch/'media').resolve() if stage=='install' else None)
    trace=(out/stage/'boot.log').read_text()
    require(trace.count('GRUB_SELECT slot=')==1 and 'HEALTH_FAILED' not in trace and 'reboot: Power down' in trace,'Unexpected boot')
    if stage=='ordinary':
        cfg=configparser.ConfigParser()
        cfg.read(evidence/arch/'update-manifest.raucm')
        root=cfg['image.rootfs']
        hash_root=session['retry']['rollback']['trial']['hash_root']
        image=base/'ordinary.qcow2'
        a=hash_root(image,base,int(root['size']),'A')
        b=hash_root(image,base,0,'B')
        require(a['prefix_sha256']==root['sha256'] and b['partition_sha256']==session['authenticated_slot_b_digest'](arch),
                'Final slot readback')
        (out/'slots.json').write_text(json.dumps({'A':a,'B':b},indent=2)+'\n')
    print(arch,stage,'passed',flush=True)


def summarize():
    record = read(evidence/'signed-bundle-verification.json')
    require(record['request_sha256']==pin,'Reviewed signing request')
    proof_files = [evidence/'signed-bundle-verification.json', evidence/'Offline-Signing/signing-request.json']
    lines = ['ZunoOS Managed Alpha 1.3.13 — signed update, rollback and dpkg backup persistence',
             '9 December 2026', '', 'Predecessor: signed 1.3.12 revision 2, initially healthy on B.',
             'Successor: 1.3.13 installed to A through the desktop update picker.',
             'Rollback: RAUC operator selection of the prior B slot after a successful A boot.', '']
    for arch in release['arches']:
        out=logs/arch
        proof=record['architectures'][arch]
        manifest=evidence/arch/'update-manifest.raucm'
        cms=evidence/'public-signatures'/(arch+'-update.cms')
        trust=scripts.parent/'build/a33-managed-alpha-r1/public/update'
        openssl='/opt/homebrew/opt/openssl@3/bin/openssl'
        chain=subprocess.check_output([openssl,'verify','-x509_strict','-check_ss_sig','-crl_check',
                  '-trusted',trust/'ca.pem','-CRLfile',trust/'crl.pem',trust/'leaf.pem'],text=True)
        decoded=subprocess.run([openssl,'cms','-verify','-binary','-inform','DER','-purpose','any','-x509_strict',
                  '-nointern','-no-CApath','-no-CAstore','-CAfile',trust/'ca.pem','-certfile',trust/'leaf.pem','-in',cms],
                  capture_output=True,check=True)
        require(release['sha'](cms)==proof['cms_sha256'] and decoded.stdout==manifest.read_bytes() and
                release['sha'](manifest)==read(evidence/'Offline-Signing/signing-request.json')['inputs'][arch+'-update-manifest.raucm']
                ==proof['manifest_sha256'],'Returned CMS identity')
        (out/'signature-check.txt').write_text(chain+decoded.stderr.decode()+'Verified signed manifest SHA-256  '+proof['manifest_sha256']+'\n')
        proof_files.extend([cms,manifest])
        original=read(out/'install/before.json')
        require(set(original)==set(files) and all(original==read(out/f) for f in
                ['install/after-install.json','updated/retained.json','updated/after-service.json','restored/retained.json']),
                'Five identical backups throughout')
        prior_log=(gate['reports']/arch/'live-1/boot.log').read_text()
        for name in files:
            require(f"{original[name]['sha256']}  {name}" in prior_log,'Earlier backup fixture mismatch: '+name)
        install_log=(out/'install/boot.log').read_text()
        require('ZUNO_TRUST VERIFIED manifest_sha256='+proof['manifest_sha256']+' payload_verity=1' in install_log
                and 'INSTALL_WORKER_COMPLETE verified_exit=0' in install_log,'Install evidence')
        require('BACKUP_VERIFIED' in (out/'updated/boot.log').read_text() and 'ORDER=B A' in (out/'updated/boot.log').read_text(),
                'Restart and rollback evidence')
        for phase,identity_text in [('install','1.3.12 | slot B'),('updated','1.3.13 | slot A'),
                                    ('restored','1.3.12 | slot B'),('ordinary','1.3.12 | slot B')]:
            require(identity_text in (out/phase/'system.txt').read_text(),'Desktop identity '+phase)
        slot=read(out/'slots.json')
        cfg=configparser.ConfigParser()
        cfg.read(manifest)
        require(slot['A']['prefix_sha256']==cfg['image.rootfs']['sha256'] and
                slot['B']['partition_sha256']==session['authenticated_slot_b_digest'](arch),'Final slots')
        lines += [f'{arch} QEMU   PASS', 'Returned CMS SHA-256             '+proof['cms_sha256'],
                  'Authenticated manifest SHA-256   '+proof['manifest_sha256'],
                  'Signed bundle SHA-256            '+proof['bundle_sha256'],
                  'Final A payload SHA-256          '+slot['A']['prefix_sha256'],
                  'Final B partition SHA-256        '+slot['B']['partition_sha256'], 'Retained backup SHA-256']
        for name in files:
            lines.append(f"  {name:22} {original[name]['sha256']}")
        lines.append('')
    lines += ['Each test used a disposable child of the earlier signed 1.3.12 live backup test.',
              'That fixture already held a backup set created with the fix applied temporarily.',
              'The temporary configuration had expired before this run. Fresh measurements were taken',
              'on B before install, on B after staging, on A before and after running the fixed',
              'backup service, and on B after rollback. All five files retained their SHA-256,',
              'inode, byte size, modification/change timestamps, owner, group and permissions.',
              'On A the four dpkg files and alternatives archive were independently compared with',
              'the live databases. A repeat service run exited successfully. The encrypted state',
              'mount and the root-only backup directory were checked on each measured boot.', '',
              'The instrumented sessions used a temporary serial console on disposable boot disks.',
              'Original GRUB configuration was restored. A final uninstrumented desktop cold boot',
              'confirmed 1.3.12 B again. The complete B partition matched the authenticated 1.3.12',
              'inventory; the installed A payload matched its signed 1.3.13 manifest.', '',
              'These results cover operator-requested rollback after a healthy update. The older',
              '1.3.12 image retains its original backup-service behavior. Existing backup data',
              'survived; new backups on the older release and automatic failed-boot rollback were',
              'outside this check. Physical ARM64 and overall Beta admission remain pending.', '',
              'Recheck the attached measurements from the dpkg-backup-1313-r1 directory with',
              'shasum -a 256 -c signed-tests/Evidence-SHA256SUMS.', '',
              'Request SHA-256   '+pin, 'Bulk QEMU artifacts   '+str(disks)]
    report=logs/'Verified-results.txt'
    report.write_text('\n'.join(lines)+'\n')
    proof_files += [p for arch in release['arches'] for p in (logs/arch).rglob('*') if p.is_file()
                    and not any(x.startswith('pilot-') for x in p.relative_to(logs).parts)]
    proof_files.append(report)
    manifest=logs/'Evidence-SHA256SUMS'
    manifest.write_text(''.join(f'{release["sha"](p)}  {p.relative_to(evidence)}\n' for p in sorted(proof_files)))
    subprocess.run(['shasum','-a','256','--quiet','-c',manifest.relative_to(evidence)],cwd=evidence,check=True)
    print(len(proof_files),'evidence files verified')


if __name__=='__main__':
    os.umask(0o077)
    import sys
    if sys.argv[1:]==['report']:
        summarize()
        raise SystemExit(0)
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('arch',choices=['amd64','arm64'])
    p.add_argument('stage',choices=['fixture','install','updated','restored','ordinary','all'])
    args=p.parse_args()
    for stage in (['fixture','install','updated','restored','ordinary'] if args.stage=='all' else [args.stage]):
        run(args.arch,stage)
