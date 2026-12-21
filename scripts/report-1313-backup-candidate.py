"""Cross-check the verified QEMU records against the public signing packet."""
import configparser
import json
import os
import pty
import select
import time
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile

scripts = Path(__file__).resolve().parent
gate = runpy.run_path(str(scripts/'check-1312-r2-dpkg-backup.py'))
bulk, evidence = gate['candidate_paths']()
release, require = gate['release'], gate['require']
sha = release['sha']


def rehearse_refusal(kit, request_hash):
    # Exercise the shipped signer up to confirmation, with just a public leaf
    # and an empty stand-in for the key. No valid private key is available.
    with tempfile.TemporaryDirectory() as temporary:
        directory = Path(temporary)
        role = directory/'custody/private/update'
        role.mkdir(parents=True)
        shutil.copyfile(scripts.parent/'build/a33-managed-alpha-r1/public/update/leaf.pem',role/'leaf.pem')
        (role/'leaf.key.pem').touch()
        packet = directory/'packet'
        shutil.copytree(kit,packet)
        args = ['/opt/homebrew/bin/python3','-I','-B',str(packet/'sign-managed-alpha-offline.py'),'--packet',str(packet),
                '--custody',str(directory/'custody'),'--enrollment',str(packet/'enrollment.txt'),
                '--output',str(directory/'public-signatures'),'--openssl','/opt/homebrew/opt/openssl@3/bin/openssl',
                '--expected-request-sha256',request_hash]
        pid, fd = pty.fork()
        if not pid:
            os.execv(args[0], args)
        transcript = bytearray()
        deadline = time.monotonic()+20
        declined = False
        try:
            while True:
                if not select.select([fd],[],[],max(0,deadline-time.monotonic()))[0]:
                    raise TimeoutError('Public-only signer rehearsal')
                try:
                    chunk = os.read(fd,4096)
                except OSError as error:
                    if error.errno != 5:
                        raise
                    break
                if not chunk:
                    break
                transcript.extend(chunk)
                if not declined and b'type SIGN-ALPHA to continue:' in transcript:
                    os.write(fd,b'CANCEL\n')
                    declined = True
        finally:
            os.close(fd)
            _, status = os.waitpid(pid,0)
        require(declined and os.waitstatus_to_exitcode(status) == 2 and
                b'Signing was not confirmed' in transcript and not (directory/'public-signatures').exists(),
                'Offline review and cancellation: '+transcript.decode(errors='replace')[-400:])
        manifest = packet/'arm64-update-manifest.raucm'
        with manifest.open('ab') as stream:
            stream.write(b'\n')
        altered = subprocess.run(args,capture_output=True,timeout=15)
        require(altered.returncode!=0 and b'Input digest mismatch' in altered.stderr
                and not (directory/'public-signatures').exists(), 'Altered manifest refusal')


def main():
    os.umask(0o077)
    kit = evidence/'Offline-Signing'
    request = json.loads((kit/'signing-request.json').read_bytes())
    request_hash = sha(kit/'signing-request.json')
    require(request['purpose']=='managed-alpha-qemu-dpkg-backup-update' and set(request['leaf_der_sha256'])=={'update'}
            and set(request['inputs'])=={f'{a}-update-manifest.raucm' for a in release['arches']}, 'Scope')
    subprocess.run(['shasum','-a','256','--quiet','-c','SHA256SUMS'],cwd=kit,check=True)
    trust = scripts.parent/'build/a33-managed-alpha-r1/public/update'
    subprocess.run(['/opt/homebrew/opt/openssl@3/bin/openssl','verify','-x509_strict','-check_ss_sig','-crl_check',
                    '-trusted',trust/'ca.pem','-CRLfile',trust/'crl.pem',trust/'leaf.pem'],check=True)
    rehearse_refusal(kit,request_hash)
    files = list(kit.iterdir())
    lines = ['ZunoOS Managed Alpha 1.3.13 QEMU update candidate — pre-signing verification','9 December 2026','',
             'Base: signed 1.3.12 revision 2. Change: send the daily Debian package database backups',
             'to a root-only directory on encrypted state and identify the successor as 1.3.13.',
             'Each build checked the entire signed source B partition before changing the disposable child.',
             'The construction envelope uses an ephemeral key. Production signing is pending.', '']
    for arch in release['arches']:
        top = evidence/arch
        boot = json.loads((top/'ordinary-1/verified.json').read_bytes())
        readback = json.loads((top/'bundle-audit/verified.json').read_bytes())
        manifest = top/'update-manifest.raucm'
        cfg = configparser.ConfigParser()
        cfg.read(manifest)
        digest = cfg['image.rootfs']['sha256']
        require(request['inputs'][arch+'-update-manifest.raucm']==sha(manifest)==readback['manifest_sha256'] and
                digest==readback['image_sha256']==boot['readback']['prefix_sha256']==sha(top/'root.squashfs') and
                boot['unsigned_preview_size']==cfg.getint('image.rootfs','size') and
                sha(top/'construction.raucb')==readback['bundle_sha256'] and
                boot['signed_base_slot_B']==gate['session']['authenticated_slot_b_digest'](arch),'Candidate evidence')
        for phase in ('build-2','fixed-1','reboot-1','ordinary-1','bundle-audit','unsigned-check'):
            files.extend(p for p in (top/phase).iterdir() if p.is_file())
        files.append(manifest)
        lines += [f'{arch} QEMU   PASS', 'Booted and packed root SHA-256   '+digest,
                  'Root bytes   '+cfg['image.rootfs']['size'], 'Manifest SHA-256   '+sha(manifest),
                  'Construction bundle SHA-256   '+readback['bundle_sha256'],
                  'Inactive A SHA-256 before and after refusal   '+readback['refused_slot_A'], '']
    lines += ['Both candidates booted slot B, created all five backup files through the existing timer,',
              'and retained them across a service rerun and a cold reboot. Database files and the',
              'alternatives archive were compared to their sources. File hashes, sizes, inode numbers',
              'and modification/change times stayed stable. An ordinary third boot with diagnostic',
              'access removed displayed 1.3.13 on B through System details and shut down cleanly.',
              'Each desktop had two virtual CPUs and 1 GiB RAM. The x86-64 guest used BIOS/TCG and',
              'ARM64 used UEFI/HVF. QEMU timings are outside the scope of this test.', '',
              'Each signed rescue guest verified the candidate bundle verity tree and the packed root.',
              'The signed 1.3.12 B desktop refused the disposable construction signature. Full inactive',
              'slot A hashes matched before and after. The kit checksum list passed. A public-only',
              'rehearsal reached the confirmation prompt and cancelled; a changed manifest was refused.',
              '', 'The first packaging attempt failed because RAUC could not hard-link its input across',
              'filesystems. The final build staged the input on a single filesystem. Only build-2 is',
              'referenced by this signing request. The small rescue image omits veritysetup, so the',
              'rescue sessions ran that binary from the verified, read-only 1.3.12 system root.', '', 'Offline signing',
              'Verify the kit checksum list and compare the signing-request.json digest below.',
              'On the offline signing Mac mount your encrypted custody volume. From Offline-Signing',
              'run sh ./sign-offline.sh and confirm SIGN-ALPHA. Enter only the update leaf passphrase.',
              'The output directory is public-signatures beside the kit. Return amd64-update.cms and',
              'arm64-update.cms. Signed installation, rollback, and any new release index follow',
              'signature verification. Physical ARM64 and overall Beta admission remain pending.',
              '', 'Signing request SHA-256   '+request_hash, 'Checksum list SHA-256   '+sha(kit/'SHA256SUMS'),
              'Bulk files on Seagate   '+str(bulk),'Signing kit and evidence on Macintosh HD2   '+str(evidence)]
    doc = evidence/'Verified-results.txt'
    doc.write_text('\n'.join(lines)+'\n')
    files.append(doc)
    manifest = evidence/'Evidence-SHA256SUMS'
    manifest.write_text(''.join(f'{sha(p)}  {p.relative_to(evidence)}\n' for p in sorted(files)))
    subprocess.run(['shasum','-a','256','--quiet','-c',manifest.name],cwd=evidence,check=True)
    print(len(files),'evidence files verified. Signing request',request_hash)


if __name__=='__main__':
    main()
