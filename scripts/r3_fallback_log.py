"""Validation specific to the one intentionally failed B session. Normal boot checks stay strict."""
import re

def validate_fallback(text):
    t=text.replace('\r','')
    failure='HEALTH_FAILED slot=B version=1.3.19 reboot_for_bootloader_fallback=1'
    if t.count('HEALTH_FAILED')!=1 or not re.search(r'ZUNO_M9 '+re.escape(failure)+r'$',t,re.M):
        raise ValueError('Expected one R3 B health failure')
    if re.search(r'Kernel panic|Oops:|I/O error|File system check failed|fsck exited|ZUNO_RESCUE_FS REFUSED|EXT4-fs error|F17 simulated|UNCORRECTED|SQUASHFS error|oom-kill|worker query timed out|HEALTHY slot=B|CONFIRM_MARKED slot=B',t):
        raise ValueError('Unexpected fault or B confirmation')
    if re.findall(r'GRUB_SELECT slot=([AB])',t)!=['B','A'] or t.count('reboot: Restarting system')!=1:
        raise ValueError('Unexpected selection or restart')
    ordered=['GRUB_SELECT slot=B',failure,'reboot: Restarting system','GRUB_SELECT slot=A','CONFIRM_MARKED slot=A',
             'HEALTHY slot=A version=1.3.10','LOGIN_ACTIVE','TRUST_REFUSED inactive_slot_untouched=1',
             'ZUNO_UPDATE_UI REFUSED','reboot: Power down']
    if [t.index(s) for s in ordered]!=sorted(t.index(s) for s in ordered):
        raise ValueError('Unexpected recovery sequence')
    return t
