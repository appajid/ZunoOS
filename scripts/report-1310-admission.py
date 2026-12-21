"""Reconcile signed 1.3.10 observations against the release admission rules."""
import hashlib
import json
from pathlib import Path
import sys

from release_readiness import CORE, TRACKS, evaluate

repo = Path(__file__).resolve().parents[1]
build = (repo / 'build').resolve()
out = build/'alpha-1.3.10-admission-r1'
candidate = 'zunoos-managed-alpha-1.3.10-admission-r1'
arches = ['amd64','arm64']
modes = ['default','wide','double','desktop','access','input','hotplug']


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def save(path, data):
    path.write_text(json.dumps(data,indent=2)+'\n')


def matched(path, expected):
    check(digest(path) == expected, f'Changed evidence {path}')
    return expected


def installed_recovery(arch, root, template):
    reports=list((out/arch).glob('signed-rescue-*/verified.json'))
    if not reports:
        return None
    result=max(reports,key=lambda p:int(p.parent.name.split('-')[-1]))
    case=read(result)
    check(case['architecture']==arch and case['version']=='1.3.10' and
          case['root_sha256']==root and case['template_sha256']==template and
          case['encrypted_new_image'] and case['verified_slots']==['A','B'] and
          case['restored_header'] and case['non_header_bytes_preserved'],'signed recovery identity')
    matched(out/'public-signatures'/f'{arch}-rescue.cms',case['rescue_cms_sha256'])
    log=result.parent/'provision.log'
    matched(log,case['serial_sha256'])
    serial=log.read_bytes()
    for marker in [b'ZUNO_TRUST RESCUE_PIN_VERIFIED',b'ZUNO_FRESH_EXPORT_VERIFIED',
                   b'ZUNO_LUKS_HEADER_FAULT_CONFIRMED',b'ZUNO_RESTORED_EXPORT_VERIFIED',b'ZUNO_RECOVERY_EXIT=0']:
        check(marker in serial, str(log)+' '+repr(marker))
    for label,role in [('fresh','disk'),('restored','recovery')]:
        boot=case['boots'][label]
        check(boot['graphical_login'] and boot['unlock']==role and boot['slot']=='A','boot evidence')
        bootlog=result.parent/f'{label}-boot.log'
        matched(bootlog,boot['serial_sha256'])
        trace=bootlog.read_bytes()
        check(b'ZUNO_M9 HEALTHY slot=A version=1.3.10' in trace and b'LOGIN_ACTIVE' in trace and
              b'ZUNO_M110 UNLOCKED' in trace,'ordinary graphical boot')
        matched(result.parent/f'{label}-desktop.png',boot['screen_sha256'])
    return dict(evidence=str(result.relative_to(out)),sha256=digest(result))


def reconcile():
    roots = {}
    accepted = {}
    for arch, prep, desktop in [('amd64',2,1),('arm64',1,2)]:
        base = out/arch/f'run-{prep}'
        rescue = read(base/'verification.json')
        check(rescue['architecture']==arch and rescue['version']=='1.3.10' and
              rescue['both_slot_roots_verified'] and rescue['unsigned_provision_refused'],arch)
        matched(base/'assembly.log',rescue['assembly_log_sha256'])
        matched(base/'cold-boot.log',rescue['cold_log_sha256'])
        roots[arch] = rescue['root_sha256']
        session = out/arch/f'desktop-{desktop}'
        auth = read(session/'verification.json')
        check(auth['suspend']['wrong_password_after_suspend']=='refused' and
              auth['suspend']['locked_before_suspend_entry'] and auth['suspend']['resumed_from_kernel_suspend']
              and auth['root_sha256']==roots[arch],'session')
        matched(session/'desktop.serial.log',auth['serial_sha256'])
        matched(session/'installed-packages.txt',auth['package_inventory_sha256'])
        matched(session/'copyright-files.txt',auth['copyright_paths_sha256'])
        trustdir = out/arch/'trust-1'
        trust = read(trustdir/'verification.json')
        check(trust['root_sha256']==roots[arch],'trust root')
        for slot,row in trust['slots'].items():
            matched(trustdir/f'{arch}-slot-{slot}.serial.log',row['serial_sha256'])
            check(row['both_slots_and_boot_state_preserved'],slot)
        check(set(trust['slots'])=={'A','B'} and
              {k for row in trust['slots'].values() for k in row['cases']}==
              {'FOREIGN','WRONG_ARCH','DAMAGED','VERSION_CLOCK','STALE_CRL'},'trust coverage')
        cases = {}
        for mode in modes:
            options = sorted((out/arch).glob(f'matrix-*/{mode}/gate.json'),reverse=True)
            if not options:
                continue
            file = options[0]
            gate = read(file)
            check(gate['root_sha256']==roots[arch] and gate['case']==mode and
                  gate['update_cms_sha256']==rescue['update']['cms_sha256'],'matrix identity')
            matched(file.parent/'runtime.json',gate['runtime_sha256'])
            runtime = read(file.parent/'runtime.json')
            matched(file.parent/'desktop.serial.log',runtime['serial_sha256'])
            for name,scan in runtime['screenshots'].items():
                matched(file.parent/f'{name}.png',scan['png_sha256'])
            cases[mode] = {'evidence':str(file.relative_to(out)),'sha256':digest(file),'qa_boot':gate['qa_boot']}
        accepted[arch] = dict(root_sha256=roots[arch],matrix=cases,template_sha256=rescue['rescue_template_sha256'],
                 session=str(session.relative_to(out)),trust=str(trustdir.relative_to(out)))
        accepted[arch]['signed_install_recovery']=installed_recovery(arch,roots[arch],rescue['rescue_template_sha256'])
    inherited = []
    for parent in ['a4-uninstall-ab-r1','a4-auto-rollback-r1']:
        folder=build/parent
        record=read(folder/'verified-results.json')
        for row in record['tests']:
            case=folder/row['evidence']
            matched(case/'desktop.serial.log',row['serial_sha256'])
            if 'root_sha256' in row:
                check(row['root_sha256']==roots[row['architecture']] and row['slot']=='B' and
                      row['version']=='1.3.10' and row['icon_absent_after_refresh'] and
                      row['icon_restored_on_reinstall'], 'prior workflow')
            else:
                matched(case/'receipt.json',row['receipt_sha256'])
                check(row['boot_sequence']==['B','A'],'prior rollback sequence')
        inherited.append({'evidence':str(folder/'verified-results.json'),'sha256':digest(folder/'verified-results.json'),
                          'cases':len(record['tests'])})
    apk=build/'desktop-app-integration-r1/third-party-apk-r1/media/Notepad-3.0.6.apk'
    apk_hash=matched(apk,'9184fd374c00d5b1246d0073750e13a9fd759c68fe8e4ba1b73be0c5d2e9b2d0')
    save(out/'verified-observations.json',dict(candidate_id=candidate,architectures=accepted,
         previous_candidate_runs_reconciled=inherited,notepad_apk=dict(sha256=apk_hash,bytes=apk.stat().st_size),
         context='Desktop matrix runs use existing installed virtual disks. The signed_install_recovery field identifies the separate fresh-install and recovery test.'))
    for track in ['qemu-alpha','x86-beta']:
        gates={gate:'bounded' for gate in CORE}
        gates.update({'physical-amd64':'pending','physical-arm64':'pending','alpha-feedback':'pending'})
        required_arches=sorted(TRACKS[track])
        rows=[]
        for gate,status in sorted(gates.items()):
            row={'id':gate,'status':status}
            if gate=='desktop-accessibility' and all(set(accepted[a]['matrix'])==set(modes) for a in required_arches):
                proof=out/f'{track}-desktop-proof.json'
                save(proof,dict(candidate_id=candidate,gate=gate,result='verified',synthetic=False,
                     architectures=required_arches,cases={a:accepted[a]['matrix'] for a in required_arches},
                     scope='Virtual desktop and accessibility matrix. Three ordinary display cases and four instrumented cases per architecture.'))
                row.update(status='passed',proof={'path':proof.name,'sha256':digest(proof)})
            if gate=='accounts-session' and all(accepted[a]['signed_install_recovery'] for a in required_arches):
                proof=out/f'{track}-account-proof.json'
                sessions={a:{'fresh_and_recovered':accepted[a]['signed_install_recovery'],
                          'session_check':accepted[a]['session']+'/verification.json',
                          'session_check_sha256':digest(out/accepted[a]['session']/'verification.json')} for a in required_arches}
                save(proof,dict(candidate_id=candidate,gate=gate,result='verified',synthetic=False,
                     architectures=required_arches,checks=sessions,
                     scope='Single local desktop account initialized during signed rescue provisioning. QEMU only.'))
                row.update(status='passed',proof={'path':proof.name,'sha256':digest(proof)})
            rows.append(row)
        data=dict(schema=1,candidate_id=candidate,track=track,architectures=required_arches,gates=rows)
        save(out/f'{track}-checklist.json',data)
        result=evaluate(data,out,track,candidate)
        save(out/f'{track}-admission.json',result)
        print(track,result['admission'],len(result['blockers']),'open gates')


if __name__=='__main__':
    reconcile()
