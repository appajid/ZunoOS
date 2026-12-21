"""Exercise encrypted boot refusal and recovery on the signed revision 2 installation."""
import argparse
import json
import os
import re
from pathlib import Path
import runpy
import secrets
import struct
import subprocess
import tempfile
import zlib

from test_desktop import chord

scripts = Path(__file__).resolve().parent
files = runpy.run_path(str(scripts/'check-1312-r2-files.py'))
session = files['session']
desktop, release, require = session['desktop'], session['release'], session['require']
bulk = release['package'].parent/'ZunoOS-1312-r2-disk-recovery'
reports = release['evidence']/'encrypted-disk-recovery'


def refusal(arch, source, disk, out):
    require(not source.stat().st_mode & 0o222 and not disk.exists(), 'Frozen source and unused output')
    subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',source,disk],check=True)
    bad = secrets.token_hex(24)
    prompt = 'Enter passphrase for /dev/vda6:'
    with tempfile.TemporaryDirectory() as name:
        tmp = Path(name)
        log = tmp/'boot.log'
        devices = ['-device','virtio-gpu-pci,xres=1024,yres=768','-device','qemu-xhci',
                   '-device','usb-kbd','-device','usb-tablet']
        if arch=='arm64':
            dtb=tmp/'qemu.dtb'
            runpy.run_path(str(scripts/'prepare-arm64-uefi-rtc-dtb.py'))['prepare_dtb'](dtb)
            devices += ['-dtb',str(dtb)]
        guest=desktop['Guest'](arch,disk,log,tmp,devices,image_format='qcow2',arm_device_tree=arch=='arm64',
                               prioritize_os_disk=True,memory_mib=1024,vcpus=2)
        try:
            guest.wait('GRUB_SELECT slot=B')
            for _ in range(3):
                guest.wait(prompt)
                guest.send(bad)
            guest.wait('M12_UNLOCK_FAILED_NO_DESKTOP',timeout=120)
            require(guest.process.wait(timeout=45)==0, 'Guest did not power off cleanly')
        finally:
            guest.close()
        trace=log.read_text()
        require(trace.count(prompt)==3 and trace.count('No key available with this passphrase')==3,
                'Expected three refusals')
        require(all(m not in trace for m in ('M12_ENCRYPTED_STATE_UNLOCKED','M12_BOOT_TRIAL slot=B try=1',
                  'GREETER_FRAME','LOGIN_ACTIVE','ZUNO_M9 HEALTHY')), 'Boot continued after refusal')
        require(bad not in trace, 'Console echoed the incorrect test passphrase')
        (out/'boot.log').write_bytes(log.read_bytes())
    disk.chmod(0o400)


def run(arch, attempt, *, candidate=release, version='1.3.12', location=None, source=None, signed=None, payload_bytes=0):
    disk_root, report_root = location or (bulk, reports)
    source = source or files['bulk']/arch/'reopen-2.qcow2'
    signed = signed or session['authenticated_slot_b_digest'](arch)
    keys=json.loads((scripts.parent/'config/c2-credentials.local.json').read_bytes())[arch]
    require(len({keys[k] for k in ('login','disk','recovery')})==3,'Distinct QA credentials required')
    directory=disk_root/arch
    directory.mkdir(parents=True,exist_ok=True)
    folder=report_root/arch
    folder.mkdir(parents=True,exist_ok=True)
    parent=f'refused-{attempt}'
    (folder/parent).mkdir()
    refusal(arch,source,directory/(parent+'.qcow2'),folder/parent)
    print(arch,'three incorrect disk keys refused before desktop',flush=True)

    def reopen(ui):
        files['show_files'](ui)
        name = files['restored']
        chord(ui.q,'ctrl','f')
        ui.event(f'SEARCH bytes={len(name)} matches=1',lambda:ui.type_text(name))
        ui.q.key('ret')
        ui.event(f"DOCUMENT_OPEN bytes={len(files['original'])}",lambda:ui.q.key('ret'))
        files['check_preview'](ui, files['original'], 'recovered-note')
        ui.q.key('esc')
        ui.q.key('esc')

    for phase in ('recovery','ordinary'):
        recovering = phase=='recovery'
        label=f'{phase}-{attempt}'
        desktop['exercise'](arch,'desktop',label,parent,'reboot',location=(disk_root,report_root),expected_slot='B',
                expected_version=version,memory_mib=1024,workflow=reopen,
                recovery_unlock=recovering,verify_login_refusal=recovering)
        trace=(folder/label/'boot.log').read_text()
        events=['GRUB_SELECT slot=B','Enter passphrase for /dev/vda6:', 'M12_ENCRYPTED_STATE_UNLOCKED',
                'ZUNO_M8 GREETER_FRAME']
        if recovering:
            events.append('ZUNO_M8 AUTH_DENIED')
        events += ['ZUNO_M8 LOGIN_ACTIVE','DOCUMENT_OPEN bytes=22','reboot: Power down']
        positions=[trace.index(marker) for marker in events]
        require(positions==sorted(positions) and all(trace.count(m)==1 for m in events),'Unexpected boot sequence')
        require(f'HEALTHY slot=B version={version}' in trace and 'HEALTH_FAILED' not in trace
                and 'GRUB_SELECT slot=A' not in trace,'Booted slot B failed health')
        print(arch,phase,'disk unlock, graphical login and note reopen passed',flush=True)
        parent=label
    root=session['retry']['rollback']['trial']['hash_root'](directory/(parent+'.qcow2'),directory,payload_bytes,'B')
    require(root['bytes']==2**30 and root['partition_sha256']==signed,'Signed slot B readback')
    (folder/parent/'result.json').write_text(json.dumps(dict(architecture=arch,version=version,slot_B_sha256=signed,
        index_sha256=candidate['sha'](candidate['package']/'release-index.json'),note=files['restored'],
        content=files['original'],rejected_disk_attempts=3,rejected_graphical_logins=1),indent=2)+'\n')


    return root


def compare_refused_state(arch, attempt, *, candidate=release, location=None, source=None):
    disk_root, report_root = location or (bulk, reports)
    parent=source or files['bulk']/arch/'reopen-2.qcow2'
    disk=disk_root/arch/f'refused-{attempt}.qcow2'
    require(not (parent.stat().st_mode | disk.stat().st_mode) & 0o222,'Expected frozen images')
    with tempfile.TemporaryDirectory() as tmp:
        ranges=[]
        for image in (parent,disk):
            gpt=Path(tmp)/(image.stem+'.gpt')
            subprocess.run(['qemu-img','dd','-f','qcow2','-O','raw','bs=512','count=34',
                            'if='+str(image),'of='+str(gpt)],check=True,capture_output=True)
            data=gpt.read_bytes()
            header=data[512:1024]
            require(header[:8]==b'EFI PART','GPT signature')
            lba,count,width,crc=struct.unpack_from('<QIII',header,72)
            table=data[lba*512:lba*512+count*width]
            require(len(table)==count*width and zlib.crc32(table)==crc and count>=6 and width>=128,'GPT entries')
            first,last=struct.unpack_from('<QQ',table,5*width+32)
            require(0<first<last,'Encrypted partition bounds')
            ranges.append((512*first,512*(last-first+1)))
        require(ranges[0]==ranges[1],'Partition 6 layout changed')
        offset,size=ranges[0]
        mapping=json.loads(subprocess.check_output(['qemu-img','map','--output=json',disk]))
        require(not any(r['depth']==0 and r['start']<offset+size and offset<r['start']+r['length']
                        for r in mapping),'Refusal allocated data over the encrypted partition')
        if candidate is release:
            session['authenticated_slot_b_digest'](arch)
        rescue=candidate['package']/'media'/arch/'managed-alpha-rescue.img'
        entries=json.loads((candidate['package']/'release-index.json').read_bytes())['artifacts']
        entry,=[r for r in entries if r['path']==str(rescue.relative_to(candidate['package']))]
        require(candidate['sha'](rescue)==entry['sha256'],'Authenticated rescue')
        vm=session['retry']['rollback']['trial']['support']
        log=Path(tmp)/'compare.log'
        extras=vm['disk_args'](parent,'qcow2','before',True)+vm['disk_args'](disk,'qcow2','after',True)
        guest=vm['Guest'](arch,rescue,log,Path(tmp),extras,readonly=True,prioritize_os_disk=True)
        hashes=[]
        try:
            vm['prompt'](guest)
            for drive in ('before','after'):
                vm['check'](guest,f'dev=; for d in /sys/block/vd*; do if test "$(cat "$d/serial")" = {drive}; '
                            'then dev=/dev/${d##*/}6; break; fi; done; test -b "$dev"; '
                            f'test "$(blockdev --getro "$dev")" = 1; test "$(blockdev --getsize64 "$dev")" = {size}; '
                            f'printf "PARTITION_{drive} "; sha256sum "$dev"',timeout=1200)
                hashes.append(re.search(rf'PARTITION_{drive} ([0-9a-f]{{64}})',log.read_text())[1])
                print(arch,drive,'encrypted partition hash captured',flush=True)
            guest.shutdown('poweroff -f')
        finally:
            guest.close()
        require(hashes[0]==hashes[1], 'Encrypted partition hash changed')
        (report_root/arch/f'refused-{attempt}'/'compare.log').write_bytes(log.read_bytes())
    (report_root/arch/f'refused-{attempt}'/'encrypted-partition.json').write_text(json.dumps(
        dict(partition=6,offset=offset,bytes=size,comparison='identical',before_sha256=hashes[0],
             after_sha256=hashes[1],allocated_overlay_bytes_in_partition=0),indent=2)+'\n')


def summarize(attempt):
    inventory=[]
    lines=['ZunoOS Managed Alpha 1.3.12 revision 2', '9 December 2026', 'Beta readiness gate — encrypted-disk recovery', '']
    for arch in release['arches']:
        folder=reports/arch
        for phase in ('refused','recovery','ordinary'):
            out=folder/f'{phase}-{attempt}'
            inventory.extend(p for p in out.iterdir() if p.is_file())
        comparison=json.loads((folder/f'refused-{attempt}'/'encrypted-partition.json').read_bytes())
        require(comparison['before_sha256']==comparison['after_sha256'] and comparison['bytes']>0
                and comparison['allocated_overlay_bytes_in_partition']==0, 'Encrypted partition comparison')
        result=json.loads((out/'result.json').read_bytes())
        require(result['slot_B_sha256']==session['authenticated_slot_b_digest'](arch),'Authenticated slot')
        lines += [f"{arch} QEMU   PASS   Full slot B SHA-256  {result['slot_B_sha256']}",
                  f"Encrypted state before and after refusal ({comparison['bytes']} bytes)  {comparison['after_sha256']}"]
    lines += ['', 'Both guests used two vCPUs, 1 GiB RAM and the same previously tested installation',
              'state on private overlays. Each received three wrong disk passphrases on the normal',
              'boot path. Each refused all three and powered off before mounting user data or',
              'starting a desktop. The following boot selected B and accepted its enrolled recovery',
              'passphrase once. The graphical greeter refused an incorrect account password before',
              'accepting the correct one. Files reopened willow.txt with “Amber leaves in autumn”.',
              'After another cold boot the original disk passphrase and graphical login worked and',
              'Files again displayed the saved note. Both full 1 GiB B partitions matched the signed',
              'release inventory. The tests used separate QA disk, recovery and login credentials.',
              '', 'Scope covers a forgotten or mistyped disk passphrase with a working recovery key',
              'and intact encrypted storage. Damaged headers and lost recovery keys are outside',
              'this gate. Read-only whole-partition comparison showed that the failed unlock boot',
              'preserved the encrypted partition on each disk. The initial host image-opts comparison',
              'reported a mismatch at 16 MiB. The overlay map showed zero allocations over the',
              'partition, and signed rescue independently read and hashed both full virtual block',
              'devices. The matching SHA-256 digests in encrypted-partition.json resolve the discrepancy.',
              '', 'Tester instructions', 'At the initial disk-unlock prompt, enter the recovery passphrase saved during installation.',
              'At the graphical greeter, enter the separate account password. After three incorrect',
              'disk passphrases the guest powers off. Boot again to retry with the recovery passphrase.',
              '', 'x86-64 used BIOS/TCG and ARM64 used UEFI/HVF. Disposable disks were',
              'on Seagate. Overall Beta admission and physical ARM64 remain pending.',
              '', 'Release-index SHA-256  '+result['index_sha256']]
    report=reports/'Verified-results.txt'
    report.write_text('\n'.join(lines)+'\n')
    inventory.append(report)
    sums=reports/'Evidence-SHA256SUMS'
    sums.write_text(''.join(f"{release['sha'](p)}  {p.relative_to(reports)}\n" for p in sorted(inventory)))
    subprocess.run(['shasum','-a','256','--quiet','-c',sums.name],cwd=reports,check=True)
    print(len(inventory),'evidence files verified')


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arch',choices=['amd64','arm64','summarize'])
    parser.add_argument('attempt',type=int)
    parser.add_argument('--compare-refusal',action='store_true')
    args=parser.parse_args()
    if args.arch=='summarize':
        summarize(args.attempt)
    elif args.compare_refusal:
        compare_refused_state(args.arch,args.attempt)
    else:
        run(args.arch,args.attempt)
