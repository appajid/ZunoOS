"""Reopen the original native document on the installed disk through an authenticated A/B transition."""
import argparse
import json
import runpy
from pathlib import Path
from time import sleep

from test_desktop import chord

repo = Path(__file__).resolve().parents[1]
native = runpy.run_path(str(repo/'scripts/test-native-editor.py'))
desktop = native['desktop']
sha = desktop['sha']
original = native['OUT']
out = original.parent/'mousepad-ab-r1'
phases = ('baseline','install','updated','rollback')


def run(arch, phase, attempt):
    candidates = out/arch
    candidates.mkdir(exist_ok=True)
    series = 'r2' if arch == 'amd64' else 'r4'
    origin = original/arch
    prior = json.loads((origin/f'{series}-install/pass.json').read_bytes())
    automatic = phase == 'automatic'
    work = out.parent/'mousepad-auto-rollback-r1'/arch if automatic else candidates
    accepted = work/f'{phase}-accepted.json'
    if accepted.exists(): raise FileExistsError(accepted)
    parent = origin/f'{series}-install.qcow2'
    previous = prior
    if automatic:
        previous=json.loads((candidates/'install-accepted.json').read_bytes())
        fixture=json.loads((work/'prepared.json').read_bytes())
        assert Path(fixture['parent'])==(candidates/previous['disk']).resolve()
        parent=work/'prepared.qcow2'
    elif phase != 'baseline':
        previous = json.loads((candidates/(phases[phases.index(phase)-1]+'-accepted.json')).read_bytes())
        parent = candidates/previous['disk']
    evidence = work/f'{phase}-{attempt}'
    disk = evidence.with_suffix('.qcow2')
    slot = 'B' if phase == 'updated' else 'A'
    version = '1.3.3' if slot=='B' else '1.3.1'
    root = (candidates if slot=='B' else origin)/'root.squashfs'
    root_hash = sha(root)
    proof = None
    if phase in ('install','updated','automatic'):
        proof = json.loads((out/'signed-bundle-verification.json').read_bytes())['architectures'][arch]
        assert sha(candidates/'media/managed-alpha.raucb')==proof['bundle_sha256']
        assert sha(candidates/'update-manifest.raucm')==proof['manifest_sha256']
    if slot=='A': assert root_hash==prior['root_sha256']
    else: assert root_hash==previous['installed_root_sha256']
    package = native['PACKAGE']
    doc = prior['document']
    receipt = dict(architecture=arch,phase=phase,disk=disk.name,slot=slot,version=version,
                   document=doc,root_sha256=root_hash)
    def exercise(stage,q,log,action,wait,login,capture,send,type_text):
        cmd = native['QA']['serial_command'](log,send,q.process)
        def click(x,y):
            q.execute('input-send-event',{'events':[{'type':'abs','data':{'axis':a,'value':0}} for a in ('x','y')]})
            sleep(.15)
            q.click(x,y)
        def enter(ch):
            if ch=='/': q.key('slash')
            else: type_text(ch)
        def verify_file():
            actual=cmd('sha256sum '+doc).split()[0]
            assert actual==prior['saved_sha256']
            receipt['document_sha256']=actual
        if stage=='greeter':
            wait('root@zunoos:/#')
            action('MOUSEPAD_AB_READY',lambda:send("stty -echo; echo MOUSEPAD_AB_''READY"))
            cmd(f'grep -qw rauc.slot={slot} /proc/cmdline && test "$(cat /usr/lib/zunoos/system-version)" = {version}')
            part=5 if slot=='B' else 4
            assert cmd(f'head -c {root.stat().st_size} /dev/vda{part} | sha256sum',timeout=450).split()[0]==root_hash
            receipt['boot_id']=cmd('cat /proc/sys/kernel/random/boot_id')
            receipt['state_uuid']=cmd('blkid -s UUID -o value /dev/mapper/zuno-state')
            assert receipt['boot_id']!=previous['boot_id'] and receipt['state_uuid']==prior['state_uuid']
            assert cmd('findmnt -nro SOURCE -T '+doc)=='/dev/mapper/zuno-state'
            cmd('test ! -e /dev/disk/by-id/virtio-zuno-native-editor')
            receipt['package_sha256']=cmd('sha256sum '+package).split()[0]
            assert receipt['package_sha256']==prior['package_sha256']
            if automatic:
                env=cmd('grub-editenv /boot-state/grub/grubenv list')
                assert {'B_TRY=1','A_OK=1','A_TRY=0'} <= set(env.splitlines())
                assert 'systemd.mask=zuno-session.service' not in cmd('cat /proc/cmdline')
                target=candidates/'root.squashfs'
                actual=cmd(f'head -c {target.stat().st_size} /dev/vda5 | sha256sum',timeout=450).split()[0]
                assert actual==sha(target)==previous['installed_root_sha256']
                assert all(previous[k]==v for k,v in proof.items())
                receipt.update(grubenv=env,retained_b_sha256=actual,bundle_sha256=proof['bundle_sha256'])
            verify_file()
            return
        if phase=='install':
            cmd('mount -t 9p -o ro,trans=virtio,version=9p2000.L rc2-qa /state/inbox')
            result=cmd('/usr/lib/zunoos/zuno-update stage managed-alpha.raucb; rc=$?; while [ "$rc" = 75 ]; do sleep 2; /usr/lib/zunoos/zuno-update stage-status; rc=$?; done; exit "$rc"',timeout=1500)
            journal=cmd('journalctl -b --no-pager | grep -E "ZUNO_TRUST VERIFIED|INSTALL_WORKER_COMPLETE" | tail -6')
            (evidence/'update.log').write_text(result+'\n'+journal+'\n')
            assert 'ZUNO_TRUST VERIFIED manifest_sha256='+proof['manifest_sha256']+' payload_verity=1' in journal
            assert 'INSTALL_WORKER_COMPLETE verified_exit=0' in journal
            target=candidates/'root.squashfs'
            receipt['installed_root_sha256']=cmd(f'head -c {target.stat().st_size} /dev/vda5 | sha256sum',timeout=450).split()[0]
            assert receipt['installed_root_sha256']==sha(target)
            receipt.update(proof)
        else:
            action('ZUNO_DESKTOP PAGE id=4',lambda:click(613,719))
            action('ZUNO_NATIVE_MOUSEPAD launch',lambda:click(135,260))
            getpid='for p in $(cat /sys/fs/cgroup/system.slice/zuno-mousepad.service/cgroup.procs 2>/dev/null); do if [ "$(cat /proc/$p/comm 2>/dev/null)" = mousepad ]; then echo $p; break; fi; done'
            native['check_until'](lambda:cmd(getpid).isdigit(),60)
            pid=cmd(getpid)
            receipt['elf_machine']=int(cmd(f'od -An -tu2 -j18 -N2 /proc/{pid}/exe'))
            assert receipt['elf_machine']==prior['elf_machine']
            try:
                native['check_until'](lambda:any('mousepad' in r['text'].lower() and int(r['top'])<85 for r in native['screen_words'](q)),45)
                native['open_saved_document'](q,doc,enter)
                capture('reopened-document')
            except Exception:
                capture('failure')
                raise
            chord(q,'ctrl','q')
            native['check_until'](lambda:cmd(getpid)=='')
            if phase=='updated':
                cmd('rauc status mark-active other && systemctl stop rauc.service && sync && grub-editenv /boot-state/grub/grubenv list | grep -Fx "ORDER=A B"')
                receipt['rollback_selected']='A'
        verify_file()
        cmd('sync')
    desktop['run'](arch,parent,disk,evidence,image_format='qcow2',expected_slot=slot,authorization=exercise,
                   qa_share=candidates/'media' if phase=='install' else None,
                   failed_trial_version='1.3.3' if automatic else None,
                   memory_mib=1536,vcpus=2,shutdown_via_console=True)
    (evidence/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
    accepted.symlink_to(evidence.name+'/receipt.json')
    print('MOUSEPAD_AB_PASS',arch,phase,flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('arch',choices=('amd64','arm64'))
    p.add_argument('phase',choices=(*phases,'automatic'))
    p.add_argument('attempt',type=int)
    run(**vars(p.parse_args()))
