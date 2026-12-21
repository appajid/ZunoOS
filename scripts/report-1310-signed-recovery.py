"""Archive and read back the evidence for the signed rescue subgate."""
from pathlib import Path
import hashlib
import json
import runpy
import tarfile

scripts=Path(__file__).resolve().parent
h=runpy.run_path(str(scripts/'report-1310-admission.py'))
out=h['out']
read=h['read']
matched=h['matched']
h['reconcile']()
observations=read(out/'verified-observations.json')
lines=['ZunoOS Managed Alpha 1.3.10 signed rescue qualification',
       '4 December 2026 • QEMU • internal evaluation', '',
       'Both architecture-specific rescue signatures were verified against the enrolled',
       'rescue leaf and current revocation list. Each signature was refused with an',
       'altered pin and when replayed against the other architecture.', '']
proofs={}
for arch in ['amd64','arm64']:
    evidence=observations['architectures'][arch]['signed_install_recovery']
    case=out/evidence['evidence']
    matched(case,evidence['sha256'])
    record=read(case)
    media=read(case.parent/'standalone.json')
    if not (media['compared_all_guest_sectors'] and media['source_qcow2_sha256']==record['overlay_sha256']):
        raise ValueError('Standalone export mismatch')
    checks=read(out/'returned-rescue-signatures.json')[arch]
    if not (checks['signature_sha256']==record['rescue_cms_sha256'] and
            checks['checks']==dict(matching='accepted',other_architecture='refused',altered='refused')):
        raise ValueError('Public CMS test mismatch')
    proofs[arch]={'verification':evidence,'standalone':dict(path=str((case.parent/'standalone.json').relative_to(out)),
                 sha256=h['digest'](case.parent/'standalone.json'))}
    lines += [arch, '  Rescue CMS SHA-256    '+record['rescue_cms_sha256'],
              '  Template SHA-256      '+record['template_sha256'],
              '  A/B root SHA-256      '+record['root_sha256'],
              '  Standalone rescue     '+media['file'], '  Whole-image SHA-256   '+media['sha256'],
              '  Verified run          '+str(case.parent.relative_to(out)),'']
lines += ['Fresh installation and recovery',
          'Each signed rescue booted read-only, refused a wrong install pin before',
          'provisioning, then created a new encrypted disk using fresh disposable',
          'disk, recovery and login credentials. Both installed root payloads matched',
          'the architecture-specific signed 1.3.10 hash and version.',
          'After exporting and reading back the clean installation, the test zeroed',
          'the LUKS header on an isolated test copy and confirmed that LUKS detection',
          'failed. The normal rescue tool restored a new copy using the bound backup.',
          'The damaged input hash was preserved. All bytes outside the header range',
          'matched the clean installation, and the restored export passed readback.',
          'Both disks cold-booted ordinary slot A. The fresh image accepted its disk',
          'credential and the restored image accepted its recovery credential. Each',
          'accepted the newly provisioned desktop password through graphical input.',
          'Slot B was read and verified on each installation. The four cold boots',
          'in this exercise used slot A. QEMU used 2 vCPUs and 1 GiB for each guest.',
          '', 'Test corrections',
          'The initial ARM assembly exposed a read-only target mount with two rescue',
          'clones attached. Sealing the standalone writable overlay removed ambiguous',
          'disk identity. A first graphical check stopped when macOS denied a QMP',
          'socket. The accepted runs use private local pipes for graphical input.',
          '', 'Admission',
          'The ordinary single-account session gate now combines new-account setup',
          'and login with the earlier lock, suspend, authorization and cleanup runs.',
          'The integrated install/recovery gate still needs full candidate-specific',
          'interruption, state migration and fresh-install application coverage.',
          'The standalone rescue files contain the enrolled signed template pins.',
          'A whole-release index signature is still pending. These media are for',
          'QEMU. ThinkPad Beta hardening and physical ARM64 are still pending.']
(out/'Signed-rescue-results.txt').write_text('\n'.join(lines)+'\n')
(out/'signed-rescue-proof-index.json').write_text(json.dumps(proofs,indent=2)+'\n')
with tarfile.open(out/'signed-rescue-test-sources.tar.gz','w:gz') as ar:
    for name in ['verify-1310-signed-rescue.py','recover-1310-fresh-install.sh','report-1310-admission.py',
                 'consolidate-1310-rescue.py','report-1310-signed-recovery.py','run-managed-alpha-qemu.py']:
        ar.add(scripts/name,arcname='scripts/'+name)
