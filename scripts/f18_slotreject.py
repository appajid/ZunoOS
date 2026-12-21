from core06_lab import *
opposite=next(a for a in arches if a!=arch)
wrong=fixture(release/update(opposite),'wrong-arch.raucb',assets[update(opposite)])
foreign=fixture(art/'construction.raucb','foreign.raucb',artifacts['construction.raucb']['sha256'])
damaged=fixture(valid,'damaged.raucb',assets[update(arch)])
damaged.chmod(0o600)
with damaged.open('r+b') as f:
    f.seek(2**20)
    old=f.read(1)
    need(len(old)==1,'payload byte')
    f.seek(-1,1)
    f.write(bytes([old[0]^1]))
damaged.chmod(0o400)
fixtures={p.name:sha(p) for p in (valid,damaged,wrong,foreign)}
need(len(set(fixtures.values()))==4,'distinct test cases')
cases=[('FOREIGN',foreign,'cms-chain-signature-time-crl'),('WRONG_ARCH',wrong,'architecture-domain-role'),
       ('DAMAGED',damaged,'child-verification'),('CLOCK',valid,'unusable-clock'),('STALE_CRL',valid,'cms-chain-signature-time-crl')]
def test(g):
    config=('compatible=zunoos-managed-alpha-'+arch+'-update','bundle-formats=verity',
            'path=/usr/lib/zunoos/trust/update/keyring.pem','check-purpose=codesign',
            'check-crl=true','allow-partial-chain=false','use-bundle-signing-time=false')
    passed(g,'POLICY',gate['certificate_checks'](g,'update')+' && '+' && '.join(f"grep -Fx '{line}' /etc/rauc/system.conf" for line in config))
    note_check(g)
    check(g,'date +%s >/run/clock-before; sha256sum /dev/vda4 /dev/vda5 /boot-state/grub/grubenv >/run/digests; cat /run/digests',600)
    for label,file,why in cases:
        if label in ('CLOCK','STALE_CRL'):
            epoch=1650000000 if label=='CLOCK' else gate['stale_epoch']('update')
            passed(g,'SET_'+label,'date -u -s @'+str(epoch))
        cmd=(f'/usr/lib/zunoos/zuno-update stage {file.name}; result=$?; '
             'while [ "$result" = 75 ]; do sleep 1; /usr/lib/zunoos/zuno-update stage-status; result=$?; done; (exit "$result")')
        raw=refused(g,label,cmd,why,expected=1,timeout=650)
        need(b'TRUST_REFUSED inactive_slot_untouched=1' in raw and b'TRUST_VERIFIED' not in raw,'refusal '+label)
        passed(g,'CLEAN_'+label,'test ! -e /state/rauc/local-candidate.raucb')
        print(arch,label,'refused',why)
    passed(g,'RESET','date -u -s "@$(cat /run/clock-before)"')
    local='/state/rauc/local-candidate.raucb'
    passed(g,'COPY',f'umask 077 && cp /state/inbox/{valid.name} {local} && chmod 0400 {local} && stat -c "%a %u %h" {local}',timeout=600)
    refused(g,'WRONG_MODE','/usr/lib/zunoos/zuno-trust verify-staged','staged-file',expected=2)
    ok=passed(g,'VALID',f'chmod 0600 {local} && stat -c "%a %u %h" {local} && /usr/lib/zunoos/zuno-trust verify-staged',timeout=600)
    need(('ZUNO_TRUST VERIFIED manifest_sha256='+spec['update']['manifest_sha256']+' payload_verity=1').encode() in ok,'positive control')
    check(g,'cd /; sha256sum -c /run/digests; umount /state/inbox',600)
    note_check(g)
disk=controlled('reject',audit_only=test)
log=logs/'reject/control.log'
text=trace(log,['GRUB_ORIGINAL_RESTORED','/dev/vda4: OK','/dev/vda5: OK','/boot-state/grub/grubenv: OK','reboot: Power down'])
need('INSTALL_WORKER_COMPLETE' not in text and 'Copying image to rootfs.' not in text,'unexpected install')
if live_r3:
    need(text.count('INSTALL_WORKER_BEGIN active=A')==text.count('TRUST_REFUSED inactive_slot_untouched=1')==5,
         'each staging worker rejected its candidate')
record_control(dict(**(packet if signed_r2 or live_r3 else {'index':packet['index']}),arch=arch,refused={l:r for l,_,r in cases},inputs=fixtures,mode_0400_refused=True,
    control=sha(log),approved_manifest=spec['update']['manifest_sha256'],unchanged=['A','B','grubenv',*notes],disk=stamp(disk)))
print('PASS',arch,'5 refusals, valid control, both slots and boot state unchanged')
