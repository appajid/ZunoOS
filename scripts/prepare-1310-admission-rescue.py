"""Prepare and cold-check a 1.3.10 rescue overlay without using signing keys."""
import argparse
import configparser
import hashlib
import json
import re
import runpy
import subprocess
import tempfile
from pathlib import Path

repo = Path(__file__).resolve().parents[1]
guest_api = runpy.run_path(str(repo / 'scripts/run-managed-alpha-qemu.py'))
digest = guest_api['digest']
ssl = '/opt/homebrew/opt/openssl@3/bin/openssl'
build = (repo / 'build').resolve()
old = build / 'managed-alpha-rc2-r3'
update = build / 'a4-uninstall-ab-r1'
evidence = build / 'alpha-1.3.10-admission-r1'
bulk = Path('/Volumes/Seagate/ZunoOS-alpha-1.3.10-admission-r1')
public = build / 'a33-managed-alpha-r1/public'
enrollment = '189ee654bab36148aa6c57502290cc6ce54235b9250d795d1ad2dd3be06b76f5'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def authenticate(arch):
    require(digest(public / 'enrollment.txt') == enrollment, 'unexpected enrollment')
    for row in (public / 'enrollment.txt').read_text().splitlines()[4:]:
        expected, name = row.split()
        require(digest(public / name) == expected, name)
    role = public / 'update'
    subprocess.run([ssl, 'verify', '-crl_check', '-CAfile', role/'ca.pem',
                    '-CRLfile', role/'crl.pem', role/'leaf.pem'], check=True)
    cms = update / 'public-signatures' / f'{arch}-update.cms'
    manifest = subprocess.check_output([ssl, 'cms', '-verify', '-binary', '-inform', 'DER',
        '-in', cms, '-CAfile', role/'ca.pem', '-nointern', '-certfile', role/'leaf.pem', '-purpose', 'any'])
    require(manifest == (update/arch/'update-manifest.raucm').read_bytes(), 'CMS content mismatch')
    cfg = configparser.ConfigParser()
    cfg.read_string(manifest.decode())
    require(cfg['update']['compatible'] == f'zunoos-managed-alpha-{arch}-update' and
            cfg['update']['version'] == '1.3.10' and cfg['bundle']['format'] == 'verity', 'manifest fields')
    root = (update/arch/'root.squashfs').resolve(strict=True)
    expected = cfg['image.rootfs']['sha256']
    require(root.stat().st_size == int(cfg['image.rootfs']['size']) and digest(root) == expected, 'root hash')
    bundle = update/arch/'media/managed-alpha.raucb'
    receipt = json.loads((update/'signed-bundle-verification.json').read_bytes())['architectures'][arch]
    require(digest(bundle) == receipt['bundle_sha256'], 'bundle hash')
    with bundle.open('rb') as stream:
        stream.seek(-8, 2)
        size = int.from_bytes(stream.read(8), 'big')
        require(size == cms.stat().st_size, 'embedded CMS length')
        stream.seek(-8-size, 2)
        require(stream.read(size) == cms.read_bytes(), 'embedded CMS')
    return root, expected, receipt


def run(arch, attempt):
    out = evidence / arch / f'run-{attempt}'
    out.mkdir(parents=True)
    bulk.mkdir(exist_ok=True)
    root, expected, receipt = authenticate(arch)
    original = (old/arch/'managed-rescue.img').resolve()
    original_sha = json.loads((old/f'signed-qa/{arch}/rescue/verified.json').read_bytes())['signed_rescue_sha256']
    require(digest(original) == original_sha, 'source rescue image mismatch')
    overlay = bulk / f'{arch}-rescue-{attempt}.qcow2'
    require(not overlay.exists(), 'overlay already exists')
    subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','raw','-b',original,overlay], check=True)
    layout = json.loads((repo/f'evidence/c2-r1/{arch}-corrected-template.json').read_bytes())
    prior_pin = (old/arch/'rescue-template-pin.txt').read_text().split()[2]
    with tempfile.TemporaryDirectory() as temp:
        extras = ['-drive', f'file={overlay},format=qcow2,if=virtio',
                  '-drive', f'file={root},format=raw,if=virtio,readonly=on']
        g = guest_api['Guest'](arch,original,out/'assembly.log',Path(temp),extras,
                               readonly=True,prioritize_os_disk=True)
        def command(shell, marker, timeout=600):
            g.send(f'( {shell} ); rc=$?; printf "\\n{marker}_EXIT=%s\\n" "$rc"')
            match = g.wait(f'\n{marker}_EXIT=', timeout=timeout)
            require(g.wait('\n',timeout=10).strip() == b'0', marker)
            return match.decode(errors='replace')
        try:
            g.wait('ZUNO_RESCUE# ')
            g.send("stty -echo; echo READY_''1310")
            g.wait('\nREADY_1310')
            command('test "$(blockdev --getro /dev/vda)" = 1 && test "$(blockdev --getro /dev/vdb)" = 0 && '
                    'test "$(blockdev --getro /dev/vdc)" = 1 && mkdir /run/pol /run/pay /run/root && '
                    'blockdev --setrw /dev/vdb3 && blockdev --setrw /dev/vdb4 && mount -o rw /dev/vdb3 /run/pol && mount -o rw /dev/vdb4 /run/pay && '
                    't=/run/pay/install-template.img && '
                    f'test "$(cat /run/pol/etc/zunoos/install-source.pin)" = "{arch} {prior_pin}" && '
                    'cmp /etc/zunoos/install-source.pin.cms /run/pol/etc/zunoos/install-source.pin.cms && '
                    f'echo "{prior_pin}  $t" | sha256sum -c', 'SOURCE')
            command('mount -t squashfs -o ro /dev/vdc /run/root && '
                    'test "$(cat /run/root/usr/lib/zunoos/system-version)" = 1.3.10 && '
                    'test -x /run/root/usr/lib/zunoos/zuno-shell && '
                    'test -x /run/root/usr/lib/zunoos/zuno-sleep-guard && '
                    'cat /run/root/usr/lib/zunoos/*-pack.pin && '
                    'ls /run/root/lib/modules && umount /run/root', 'ROOT')
            g.send('t=/run/pay/install-template.img; L=$(losetup --find --show --partscan "$t"); udevadm settle')
            for i,name in ((4,'ordinary-a'), (5,'ordinary-b')):
                sl = layout['slots'][name]
                command(f'd="${{L}}p{i}" && test "$(cat /sys/class/block/${{d##*/}}/start)" = {sl["offset"]//512} && '
                    f'test "$(blockdev --getsize64 "$d")" = {sl["slot_bytes"]} && '
                    'dd if=/dev/vdc of="$d" bs=4M conv=notrunc,fsync && '
                    f'head -c {root.stat().st_size} "$d" | sha256sum | grep -F {expected} && '
                    f'cmp -n {sl["slot_bytes"]-root.stat().st_size} -i {root.stat().st_size}:0 "$d" /dev/zero',
                    f'SLOT{i}')
            pin_output = command('losetup -d "$L" && sync && sha256sum "$t"', 'NEWPIN')
            pin = re.search(r'([0-9a-f]{64})  /run/pay/install-template.img', pin_output).group(1)
            command('p=/run/pol/etc/zunoos/install-source.pin && '
                    f'printf "%s\\n" "{arch} {pin}" >"$p" && rm "$p.cms" && '
                    'sync && umount /run/pay && umount /run/pol', 'UNSIGNED')
            g.shutdown('poweroff -f')
        finally:
            g.close()
        g = guest_api['Guest'](arch,overlay,out/'cold-boot.log',Path(temp),readonly=True,image_format='qcow2')
        try:
            g.wait('ZUNO_RESCUE# ')
            g.send("stty -echo; echo COLD_''1310")
            g.wait('\nCOLD_1310')
            command(f'test "$(cat /etc/zunoos/install-source.pin)" = "{arch} {pin}" && '
                    f'echo "{pin}  /payload/install-template.img" | sha256sum -c && '
                    'test ! -e /etc/zunoos/install-source.pin.cms', 'COLD')
            denial = command('zuno-provision --help; test "$?" = 2','REFUSAL')
            require('ZUNO_TRUST REFUSED file-open' in denial and 'Usage: zuno-provision' not in denial, 'unsigned rescue refusal')
            g.shutdown('poweroff -f')
        finally:
            g.close()
    (out/'rescue-template-pin.txt').write_text(f'ZUNO_RESCUE_PIN_V1\n{arch} {pin}\n')
    record = dict(architecture=arch,version='1.3.10',root_sha256=expected,rescue_template_sha256=pin,
                  source_rescue_sha256=original_sha,overlay=str(overlay),overlay_sha256=digest(overlay),
                  assembly_log_sha256=digest(out/'assembly.log'),cold_log_sha256=digest(out/'cold-boot.log'),
                  both_slot_roots_verified=True,unsigned_provision_refused=True,update=receipt)
    (out/'verification.json').write_text(json.dumps(record,indent=2)+'\n')
    print(arch, '1.3.10 rescue preparation and unsigned cold check passed', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arch',choices=['amd64','arm64'])
    parser.add_argument('attempt',type=int)
    args=parser.parse_args()
    run(args.arch,args.attempt)
