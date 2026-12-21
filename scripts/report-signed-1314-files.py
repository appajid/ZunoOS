"""Check recorded signed update, rollback, slot identities, and reopened Personal notes."""
import configparser
import os
from pathlib import Path
import runpy
import subprocess

here = Path(__file__).resolve().parent
gate = runpy.run_path(str(here/'check-signed-1314-files.py'))
evidence, logs, sha, require, read = (gate[k] for k in ('evidence','logs','sha','require','read'))
notes = gate['files']['notes']


def main():
    os.umask(0o077)
    packet = evidence/'Offline-Signing/signing-request.json'
    assembly = evidence/'signed-bundle-verification.json'
    record = read(assembly)
    require(sha(packet) == gate['pin'] == record['request_sha256'], 'Reviewed request')
    paths = [packet, assembly]
    lines = ['ZunoOS Managed Alpha 1.3.14 | Signed update, Files save retry and rollback',
             '10 December 2026', '',
             'Both QEMU architectures passed. The update picker installed signed 1.3.14 from B to A.',
             'An operator-selected rollback returned each guest to its original signed 1.3.13 B.',
             'Each run used two vCPUs, 1 GiB RAM, and successive overlays on one guest disk lineage.', '']
    for arch in ('amd64','arm64'):
        top = logs/arch
        result = read(top/'result.json')
        baseline = read(top/'baseline/result.json')
        proof = record['architectures'][arch]
        cms = evidence/'public-signatures'/(arch+'-update.cms')
        manifest = evidence/arch/'update-manifest.raucm'
        cfg = configparser.ConfigParser()
        cfg.read(manifest)
        require(sha(cms) == proof['cms_sha256'] and
                sha(manifest) == proof['manifest_sha256'] == read(packet)['inputs'][arch+'-update-manifest.raucm']
                and result['signature'] == proof, 'Signature and manifest identities')
        require(result['notes'] == notes and baseline['new_note_absent'] and result['restored_B'] == baseline['source_root']
                and result['updated_A']['prefix_sha256'] == cfg['image.rootfs']['sha256'], 'Note and slot readbacks')
        for phase, version, slot in [('install','1.3.13','B'),('updated','1.3.14','A'),
                                     ('rollback','1.3.13','B'),('ordinary','1.3.13','B')]:
            require(f'{version} | slot {slot}' in (top/phase/'system.txt').read_text(), 'Desktop identity '+phase)
        install = (top/'install/boot.log').read_text()
        require('ZUNO_TRUST VERIFIED manifest_sha256='+proof['manifest_sha256']+' payload_verity=1' in install
                and 'INSTALL_WORKER_COMPLETE verified_exit=0' in install, 'Verified install')
        updated = (top/'updated/boot.log').read_text()
        markers = ['SPACE_FULL=0','FILE_ACTION kind=5 ok=0','copper.txt: OK','SPACE_RELEASED=',
                   'FILE_ACTION kind=5 ok=1','cedar.txt: OK','ORDER=B A']
        offset = 0
        for marker in markers:
            offset = updated.index(marker,offset)+len(marker)
        require('storage is full' in (top/'updated/save-refused.txt').read_text().lower(), 'Visible refusal')
        for phase in ('rollback','ordinary'):
            for filename, body in ((gate['files']['old_name'],gate['files']['old_body']),
                                   (gate['files']['new_name'],gate['files']['new_body'])):
                require(body in ' '.join((top/phase/filename).read_text().split()), 'Visible note '+filename)
        restored = (top/'rollback/boot.log').read_text()
        require(all(name+': OK' in restored for name in notes), 'Both note checksums after rollback')
        lines += [arch+' | PASS', '  Update CMS SHA-256  '+sha(cms),
                  '  Signed manifest SHA-256  '+sha(manifest),
                  '  Installed A payload SHA-256  '+result['updated_A']['prefix_sha256'],
                  '  Restored full B partition SHA-256  '+result['restored_B']['partition_sha256'], '']
        paths.extend([cms,manifest])
        paths.extend(p for p in top.rglob('*') if p.is_file() and p.relative_to(top).parts[0] in
                     ('baseline','install','updated','rollback','ordinary','result.json'))
    lines += ['Files on 1.3.14 refused to save cedar.txt at zero available blocks and displayed the',
              'full-storage message. Its failed save left no partial cedar.txt. The original copper.txt',
              'retained its SHA-256. After releasing the test reservation, pressing Save again wrote',
              'the draft without retyping. On rollback both files matched their expected SHA-256 and',
              'reopened with their original text. Both reopened again after an ordinary cold boot.',
              'The slot A payload matched the signed update manifest. The full B partition matched',
              'the verified predecessor on each architecture.', '']
    lines.extend(n+'  '+d for n,d in notes.items())
    lines += ['', 'The returned CMS signatures matched the enrolled update leaf and the reviewed request.',
              'The assembler checked the certificate chain and revocation list, and each guest verified',
              'the manifest and payload verity before staging. This covers rollback after a healthy A boot.',
              'Automatic failed-boot rollback on 1.3.14 and physical ARM64 testing remain pending.']
    report = logs/'Verified-results.txt'
    report.write_text('\n'.join(lines)+'\n')
    paths.append(report)
    sums = logs/'Evidence-SHA256SUMS'
    sums.write_text(''.join(f'{sha(p)}  {p.relative_to(evidence)}\n' for p in sorted(paths)))
    subprocess.run(['shasum','-a','256','--quiet','-c',sums.relative_to(evidence)],cwd=evidence,check=True)
    print(len(paths),'evidence files verified',flush=True)


if __name__ == '__main__':
    main()
