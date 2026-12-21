"""Check the pre-mount verifier separately on every selection, including the failed B."""
import re
from r3_fallback_log import validate_fallback

def verified_slots(text, sequence, roots):
    t=text.replace('\r','')
    if sequence=='BA':
        validate_fallback(t)
    elif 'HEALTH_FAILED' in t or 'reboot: Restarting system' in t:
        raise ValueError('Unexpected health failure or restart')
    if (re.findall('GRUB_SELECT slot=([AB])',t)!=list(sequence)
        or t.count('ZUNO_ROOT BEGIN')!=len(sequence) or t.count('ZUNO_ROOT VERIFIED')!=len(sequence)
        or re.search(r'ZUNO_ROOT (?:REFUSED|BLOCKED)|fsck\.squashfs|SQUASHFS error|File system check failed|Kernel panic|oom-kill|I/O error',t)):
        raise ValueError('Unexpected selection or root check')
    for i,slot in enumerate(sequence):
        part=t.split('GRUB_SELECT slot=')[1+i]
        n=2**30 if slot=='A' else roots['size']
        steps=[f'ZUNO_ROOT BEGIN slot={slot} bytes={n}',f'ZUNO_ROOT VERIFIED slot={slot} bytes={n} sha256={roots[slot]}',
               'Running /scripts/local-bottom','M12_BOOT_TRIAL slot='+slot,'M12_ENCRYPTED_STATE_UNLOCKED']
        if sequence=='BA' and slot=='B':
            steps+=['HEALTH_FAILED slot=B','reboot: Restarting system']
            if 'LOGIN_ACTIVE' in part:raise ValueError('Failed slot reached login')
        else:
            steps+=['CONFIRM_MARKED slot='+slot,'HEALTHY slot='+slot,'LOGIN_ACTIVE','reboot: Power down']
        positions=[part.index(s) for s in steps]
        if positions!=sorted(positions):raise ValueError('Boot ordering')
    return sequence
